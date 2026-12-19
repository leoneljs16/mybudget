"""Intégrations Android facultatives : partage de fichiers, presse-papiers."""

import os
import sys


def is_android():
    return hasattr(sys, "getandroidapilevel") or bool(os.environ.get("ANDROID_ARGUMENT"))


def publish_to_downloads(path, mime="application/octet-stream"):
    """Copie un fichier dans Téléchargements et retourne (uri, nom) ou None."""
    if not is_android():
        return None
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mActivity
        resolver = activity.getContentResolver()
        filename = os.path.basename(path)
        sdk = sys.getandroidapilevel() if hasattr(sys, "getandroidapilevel") else 0
        if sdk >= 29:
            ContentValues = autoclass("android.content.ContentValues")
            MediaColumns = autoclass("android.provider.MediaStore$MediaColumns")
            Downloads = autoclass("android.provider.MediaStore$Downloads")
            values = ContentValues()
            values.put(MediaColumns.DISPLAY_NAME, filename)
            values.put(MediaColumns.MIME_TYPE, mime)
            uri = resolver.insert(Downloads.EXTERNAL_CONTENT_URI, values)
            if uri is None:
                return None
            output = resolver.openOutputStream(uri)
            FileInputStream = autoclass("java.io.FileInputStream")
            input_stream = FileInputStream(path)
            buffer = bytearray(8192)
            while True:
                length = input_stream.read(buffer)
                if length <= 0:
                    break
                output.write(buffer, 0, length)
            input_stream.close()
            output.flush()
            output.close()
            return uri, filename
        Environment = autoclass("android.os.Environment")
        File = autoclass("java.io.File")
        Uri = autoclass("android.net.Uri")
        downloads = Environment.getExternalStoragePublicDirectory(
            Environment.DIRECTORY_DOWNLOADS
        )
        dest = File(downloads, filename)
        FileInputStream = autoclass("java.io.FileInputStream")
        FileOutputStream = autoclass("java.io.FileOutputStream")
        input_stream = FileInputStream(path)
        output = FileOutputStream(dest)
        buffer = bytearray(8192)
        while True:
            length = input_stream.read(buffer)
            if length <= 0:
                break
            output.write(buffer, 0, length)
        input_stream.close()
        output.flush()
        output.close()
        return Uri.fromFile(dest), filename
    except Exception:
        return None


def share_file(path, mime="application/octet-stream", title="Partager"):
    """Partage un fichier via la feuille de partage Android (best effort)."""
    if not is_android():
        return False
    try:
        from jnius import autoclass, cast
        published = publish_to_downloads(path, mime)
        if not published:
            return False
        uri, _filename = published
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mActivity
        Intent = autoclass("android.content.Intent")
        String = autoclass("java.lang.String")
        intent = Intent(Intent.ACTION_SEND)
        intent.setType(mime)
        intent.putExtra(Intent.EXTRA_STREAM, cast("android.os.Parcelable", uri))
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        chooser = Intent.createChooser(intent, String(title))
        activity.startActivity(chooser)
        return True
    except Exception:
        return False


def _backup_dirs(backup_dir=None):
    """Dossiers susceptibles de contenir des sauvegardes MyBudget."""
    candidates = []
    if backup_dir:
        candidates.append(backup_dir)
    if is_android():
        try:
            from jnius import autoclass
            Environment = autoclass("android.os.Environment")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            downloads = Environment.getExternalStoragePublicDirectory(
                Environment.DIRECTORY_DOWNLOADS
            )
            if downloads is not None:
                candidates.append(str(downloads.getAbsolutePath()))
            for directory in (Environment.DIRECTORY_DOWNLOADS, None):
                files_dir = activity.getExternalFilesDir(directory)
                if files_dir is not None:
                    candidates.append(str(files_dir.getAbsolutePath()))
        except Exception:
            pass
        try:
            from android.storage import app_storage_path
            candidates.append(app_storage_path())
        except Exception:
            pass
    else:
        home = os.path.expanduser("~")
        candidates.extend([
            os.path.join(home, "Downloads"),
            os.path.join(home, "Téléchargements"),
            os.path.join(home, "Desktop"),
            os.getcwd(),
        ])
    seen = set()
    result = []
    for path in candidates:
        if not path or not os.path.isdir(path):
            continue
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        result.append(path)
    return result


def find_backup_candidates(backup_dir=None):
    """Liste les fichiers JSON de sauvegarde MyBudget disponibles."""
    import json
    from datetime import datetime

    items = []
    seen = set()
    for directory in _backup_dirs(backup_dir):
        try:
            names = os.listdir(directory)
        except OSError:
            continue
        for name in names:
            if not name.lower().endswith(".json"):
                continue
            path = os.path.join(directory, name)
            real = os.path.realpath(path)
            if real in seen or not os.path.isfile(path):
                continue
            seen.add(real)
            try:
                stat = os.stat(path)
                if stat.st_size > 50 * 1024 * 1024:
                    continue
                with open(path, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                if not (isinstance(payload, dict)
                        and payload.get("app") == "MyBudget"
                        and isinstance(payload.get("tables"), dict)):
                    continue
            except (OSError, ValueError, json.JSONDecodeError):
                continue
            items.append({
                "path": path,
                "filename": name,
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime(
                    "%d/%m/%Y %H:%M"
                ),
                "mtime": stat.st_mtime,
            })
    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items

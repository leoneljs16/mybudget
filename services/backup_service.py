"""Sauvegarde et restauration complète des données (JSON)."""

import json
import os
from datetime import datetime

from config import APP_NAME, APP_VERSION, BACKUP_PREFIX
from database import migrations
from utils.dates import now_iso


class BackupService:
    def __init__(self, db, backup_dir):
        self.db = db
        self.backup_dir = backup_dir
        os.makedirs(self.backup_dir, exist_ok=True)

    def create_backup(self, path=None):
        exported = self.db.export_data()
        payload = {
            "app": APP_NAME,
            "app_version": APP_VERSION,
            "schema_version": migrations.SCHEMA_VERSION,
            "created_at": now_iso(),
            "tables": exported["tables"],
        }
        if path is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(self.backup_dir, f"{BACKUP_PREFIX}_{stamp}.json")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        return path

    @staticmethod
    def validate_payload(payload):
        if not isinstance(payload, dict):
            raise ValueError("Fichier de sauvegarde illisible.")
        if payload.get("app") != APP_NAME:
            raise ValueError("Ce fichier n'est pas une sauvegarde MyBudget.")
        try:
            version = int(payload.get("schema_version", 0))
        except (TypeError, ValueError):
            raise ValueError("Version de sauvegarde invalide.")
        if version > migrations.SCHEMA_VERSION:
            raise ValueError(
                "Cette sauvegarde provient d'une version plus récente de MyBudget."
            )
        tables = payload.get("tables")
        if not isinstance(tables, dict):
            raise ValueError("Sauvegarde invalide : données manquantes.")
        required = set(migrations.table_names())
        missing = required - set(tables.keys())
        if missing:
            raise ValueError("Sauvegarde incomplète : certaines tables sont absentes.")
        for table in required:
            if not isinstance(tables[table], list):
                raise ValueError("Sauvegarde invalide : format de table incorrect.")
        return payload

    def load_backup(self, path):
        if not os.path.isfile(path):
            raise ValueError("Fichier de sauvegarde introuvable.")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError):
            raise ValueError("Fichier de sauvegarde illisible ou corrompu.")
        return self.validate_payload(payload)

    def restore_backup(self, path):
        payload = self.load_backup(path)
        self.db.import_data(payload)
        return payload

    def list_backups(self):
        if not os.path.isdir(self.backup_dir):
            return []
        items = []
        for name in os.listdir(self.backup_dir):
            if not (name.startswith(BACKUP_PREFIX) and name.endswith(".json")):
                continue
            path = os.path.join(self.backup_dir, name)
            try:
                stat = os.stat(path)
            except OSError:
                continue
            items.append({
                "path": path,
                "filename": name,
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).strftime(
                    "%d/%m/%Y %H:%M"
                ),
            })
        items.sort(key=lambda item: item["modified"], reverse=True)
        # tri secondaire fiable par date de modification réelle
        items.sort(key=lambda item: os.path.getmtime(item["path"]), reverse=True)
        return items

    def delete_backup(self, path):
        base = os.path.realpath(self.backup_dir)
        real = os.path.realpath(path)
        if not (real == base or real.startswith(base + os.sep)):
            raise ValueError("Chemin de sauvegarde invalide.")
        if not os.path.isfile(real):
            return False
        os.remove(real)
        return True

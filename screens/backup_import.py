"""Import d'une sauvegarde JSON externe ou locale."""

import os

from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard

from components.cards import empty_state, info_banner, section_header
from components.theme import hex_rgba, palette
from components.ui import icon_badge, icon_button, label, primary_button
from screens.base import BaseScreen
from utils.dates import now_iso
from utils.platform_utils import find_backup_candidates


class BackupImportScreen(BaseScreen):
    name = "backup_import"

    def build_ui(self):
        app = self.app
        pal = palette(app)
        root = MDBoxLayout(orientation="vertical", md_bg_color=pal["bg"])
        root.add_widget(self.make_toolbar(
            "Importer une sauvegarde", back=True,
            actions=[("refresh", lambda *a: self.refresh())],
        ))
        scroll, body = self.scroll_body(pad_top=dp(4))
        root.add_widget(scroll)

        body.add_widget(info_banner(
            app,
            "La restauration remplace toutes les données actuelles par le "
            "contenu du fichier choisi. Une sauvegarde de sécurité est "
            "recommandée avant de continuer.",
            tone="amber", icon_name="alert-circle",
        ))

        candidates = find_backup_candidates(app.backup.backup_dir)
        if not candidates:
            body.add_widget(empty_state(
                app, "backup-restore", "Aucune sauvegarde trouvée",
                "Placez un fichier JSON MyBudget dans le dossier "
                "Téléchargements de l'appareil, ou créez d'abord une "
                "sauvegarde depuis les réglages.",
                action_text="Actualiser", on_action=self.refresh,
                height=dp(240),
            ))
            body.add_widget(primary_button(
                app, "Créer une sauvegarde maintenant", self._create_backup,
                height=46,
            ))
            self.set_root(root)
            return

        body.add_widget(section_header(
            app, f"{len(candidates)} fichier(s) détecté(s)",
        ))
        for item in candidates:
            body.add_widget(self._candidate_row(item, pal))
        body.add_widget(primary_button(
            app, "Créer une sauvegarde maintenant", self._create_backup,
            height=46,
        ))
        self.set_root(root)

    def _candidate_row(self, item, pal):
        app = self.app
        row = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(72),
            padding=[dp(10), dp(8), dp(6), dp(8)],
            spacing=dp(8),
            radius=[dp(16)] * 4,
            md_bg_color=pal["surface"],
            elevation=0,
            ripple_behavior=True,
        )
        row.on_release = lambda *a, i=item: self._restore_confirm(i)
        row.add_widget(icon_badge(
            "file-document", pal["blue"],
            hex_rgba(pal["blue"], 0.24 if pal["is_dark"] else 0.14), size=36,
        ))
        middle = MDBoxLayout(orientation="vertical", size_hint_x=1, spacing=dp(1))
        middle.add_widget(label(
            app, item["filename"], size=10.5, bold=True, color=pal["text"],
            adaptive=False, size_hint_y=None, height=dp(17), valign="middle",
            max_chars=28,
        ))
        size_ko = max(item["size"] / 1024.0, 0.1)
        middle.add_widget(label(
            app, f"{item['modified']} · {size_ko:.1f} Ko".replace(".", ","),
            size=9.5, color=pal["muted"], adaptive=False, size_hint_y=None,
            height=dp(15), valign="middle", max_chars=36,
        ))
        folder = os.path.basename(os.path.dirname(item["path"])) or item["path"]
        middle.add_widget(label(
            app, "Dossier : " + folder, size=9, color=pal["muted"],
            adaptive=False, size_hint_y=None, height=dp(14),
            valign="middle", max_chars=38,
        ))
        row.add_widget(middle)
        row.add_widget(icon_button(
            "backup-restore", (lambda i=item: self._restore_confirm(i)),
            pal["emerald"], size=20, width=dp(36),
        ))
        return row

    def _restore_confirm(self, item):
        self.app.dialogs.confirm(
            "Restaurer cette sauvegarde",
            f"Toutes les données actuelles seront remplacées par le contenu de "
            f"« {item['filename']} ». Cette action est irréversible.",
            lambda i=item: self.app.restore_backup_from(i["path"]),
            confirm_text="Restaurer", destructive=True,
        )

    def _create_backup(self):
        try:
            path = self.app.backup.create_backup()
        except Exception as exc:
            self.snack(f"Sauvegarde impossible : {exc}")
            return
        self.app.settings.last_backup_at = now_iso()
        self.snack("Sauvegarde créée : " + os.path.basename(path))
        self.refresh()

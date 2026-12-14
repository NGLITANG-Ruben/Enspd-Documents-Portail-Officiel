import re

from django.conf import settings
from django.test import SimpleTestCase

TAILLE_MAX = 2 * 1024 * 1024  # 2 Mo par image


class ReadmeTests(SimpleTestCase):
    def images(self):
        texte = (settings.BASE_DIR / "README.md").read_text(encoding="utf-8")
        chemins = re.findall(r'src="([^"]+)"', texte)
        chemins += re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", texte)
        return [c for c in chemins if not c.startswith(("http://", "https://"))]

    def test_le_readme_presente_les_interfaces(self):
        self.assertGreaterEqual(len(self.images()), 15)

    def test_toutes_les_images_du_readme_existent_et_sont_des_png(self):
        for chemin in self.images():
            with self.subTest(image=chemin):
                fichier = settings.BASE_DIR / chemin
                self.assertTrue(fichier.is_file(), f"Image introuvable : {chemin}")
                self.assertEqual(fichier.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                self.assertLess(fichier.stat().st_size, TAILLE_MAX)

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backup_manager as bm


class TestBackupManager(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="st_unittest_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_is_subpath(self):
        parent = os.path.join(self.tmp, "origen")
        child = os.path.join(parent, "sub", "respaldo")
        other = os.path.join(self.tmp, "otro")
        self.assertTrue(bm.is_subpath(child, parent))
        self.assertTrue(bm.is_subpath(parent, parent))
        self.assertFalse(bm.is_subpath(other, parent))

    def test_update_manifest_merges_modules(self):
        bm.update_manifest(self.tmp, {"source_user": "Nitro", "user_folders": ["Escritorio"]})
        bm.update_manifest(self.tmp, {"units": [{"id": "E", "original_path": "E:\\", "is_drive": True}]})
        bm.update_manifest(self.tmp, {"drivers_exported": True, "drivers_count": 7})

        loaded = bm.load_backup_source(self.tmp)
        self.assertTrue(loaded["has_manifest"])
        m = loaded["manifest"]
        self.assertEqual(m["source_user"], "Nitro")
        self.assertEqual(m["user_folders"], ["Escritorio"])
        self.assertEqual(m["units"][0]["id"], "E")
        self.assertTrue(m["drivers_exported"])
        self.assertEqual(m["drivers_count"], 7)

    def test_load_backup_source_legacy_and_profile_isolated(self):
        # Estructura heredada: Usuario/Escritorio
        legacy_dir = os.path.join(self.tmp, "legacy")
        os.makedirs(os.path.join(legacy_dir, "Usuario", "Escritorio"))
        loaded_legacy = bm.load_backup_source(legacy_dir)
        self.assertEqual(len(loaded_legacy["user_folders"]), 1)
        self.assertEqual(loaded_legacy["user_folders"][0]["name"], "Escritorio")
        self.assertEqual(loaded_legacy["user_folders"][0]["profile"], "")

        # Estructura nueva aislada por perfil: Usuario/Juan/Documentos
        new_dir = os.path.join(self.tmp, "new")
        os.makedirs(os.path.join(new_dir, "Usuario", "Juan", "Documentos"))
        loaded_new = bm.load_backup_source(new_dir)
        self.assertEqual(len(loaded_new["user_folders"]), 1)
        self.assertEqual(loaded_new["user_folders"][0]["name"], "Documentos")
        self.assertEqual(loaded_new["user_folders"][0]["profile"], "Juan")

    def test_resolve_unique_unit_id(self):
        folder_a = os.path.join(self.tmp, "A", "Datos")
        folder_b = os.path.join(self.tmp, "B", "Datos")
        os.makedirs(folder_a)
        os.makedirs(folder_b)

        dest = os.path.join(self.tmp, "dest")
        os.makedirs(dest)

        id_a = bm.resolve_unique_unit_id(dest, folder_a)
        self.assertEqual(id_a, "Datos")
        bm.update_manifest(dest, {"units": [{"id": id_a, "original_path": folder_a, "is_drive": False}]})

        # Re-ejecutar exactamente la misma ruta debe reutilizar su ID (soporte incremental)
        self.assertEqual(bm.resolve_unique_unit_id(dest, folder_a), "Datos")

        # Otra carpeta con el mismo nombre recibe Datos_2
        id_b = bm.resolve_unique_unit_id(dest, folder_b)
        self.assertEqual(id_b, "Datos_2")

    def test_extract_robocopy_errors(self):
        log_file = os.path.join(self.tmp, "test.log")
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(
                "Nuevo arch D:\\ok.txt\n"
                "2026/12/24 12:17:43 ERROR 5 (0x00000005) Copiando archivo D:\\secreto.dat\n"
                "Acceso denegado.\n"
                "ERROR: SE SUPERÓ EL LÍMITE DE REINTENTOS.\n"
                "=== Código de salida robocopy: 9 (ERROR) ===\n"
            )
        errs = bm.extract_robocopy_errors(log_file)
        self.assertEqual(len(errs), 1)
        self.assertIn("secreto.dat", errs[0])
        self.assertIn("Acceso denegado", errs[0])

    def test_robocopy_excludes_recycle_and_system_volume(self):
        src = os.path.join(self.tmp, "src")
        dst = os.path.join(self.tmp, "dst")
        os.makedirs(os.path.join(src, "$RECYCLE.BIN", "S-1"))
        os.makedirs(os.path.join(src, "System Volume Information"))
        with open(os.path.join(src, "$RECYCLE.BIN", "S-1", "trash.txt"), "w") as f:
            f.write("x")
        with open(os.path.join(src, "System Volume Information", "WPSettings.dat"), "w") as f:
            f.write("x")
        with open(os.path.join(src, "usuario.txt"), "w") as f:
            f.write("hola")

        stats_seen = []
        code, ok = bm.run_robocopy(
            src, dst, multithread=True, thread_count=4,
            on_stats=lambda c, e: stats_seen.append((c, e)),
        )
        self.assertTrue(ok)
        self.assertLess(code, 8)
        self.assertEqual(os.listdir(dst), ["usuario.txt"])
        self.assertTrue(len(stats_seen) > 0)

    def test_estimate_dir_size_gb(self):
        src = os.path.join(self.tmp, "sz")
        os.makedirs(os.path.join(src, "$RECYCLE.BIN"))
        with open(os.path.join(src, "a.bin"), "wb") as f:
            f.write(b"0" * 1024 * 1024)  # 1 MB
        with open(os.path.join(src, "$RECYCLE.BIN", "skip.bin"), "wb") as f:
            f.write(b"0" * 5 * 1024 * 1024)  # excluido
        size_gb, truncated = bm.estimate_dir_size_gb([src])
        self.assertFalse(truncated)
        self.assertAlmostEqual(size_gb, 1 / 1024, places=3)


if __name__ == "__main__":
    unittest.main()

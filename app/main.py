"""Punto de entrada del Anonimizador (macOS y Windows).

Opciones:
  --autoprueba [archivo]  comprueba que los resultados coinciden con la referencia y termina
                          (código 0 = correcto); si se indica un archivo, guarda ahí el informe
  --diagnostico      muestra versiones y una prueba de OCR y termina
  --medir-arranque   abre la ventana, avisa con "VENTANA" en cuanto aparece y termina
                     (con ANONIMIZADOR_T0 y ANONIMIZADOR_ARRANQUE_ARCHIVO guarda los segundos en ese archivo)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _preparar_registro():
    """En la app compilada no hay consola: los errores se guardan en un archivo de registro."""
    if sys.stderr is not None and sys.stdout is not None:
        return
    if sys.platform == "win32":
        carpeta = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Anonimizador")
    else:
        carpeta = os.path.join(os.path.expanduser("~"), "Library", "Logs")
    try:
        os.makedirs(carpeta, exist_ok=True)
        registro = open(os.path.join(carpeta, "Anonimizador.log"), "a", encoding="utf-8", buffering=1)
    except OSError:
        registro = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = registro
    if sys.stderr is None:
        sys.stderr = registro


def main() -> int:
    _preparar_registro()
    args = sys.argv[1:]
    if "--autoprueba" in args:
        from anonimizador import autoprueba
        i = args.index("--autoprueba")
        archivo = args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith("--") else None
        lineas = []

        def salida(texto):
            lineas.append(texto)
            print(texto, flush=True)
        try:
            correcto = autoprueba.ejecutar(salida=salida)
        except Exception as e:  # noqa: BLE001
            import traceback
            salida(f"Error: {e}\n{traceback.format_exc()}")
            correcto = False
        salida("AUTOPRUEBA SUPERADA" if correcto else "AUTOPRUEBA FALLIDA")
        if archivo:
            with open(archivo, "w", encoding="utf-8") as f:
                f.write("\n".join(lineas) + "\n")
        return 0 if correcto else 1
    if "--diagnostico" in args:
        from anonimizador import diagnostico
        print(diagnostico.informe())
        return 0

    if sys.platform == "darwin" and not getattr(sys, "frozen", False):
        # Solo al ejecutar desde el código fuente: nombre correcto en la barra de menús
        # (en la app compilada lo pone el propio paquete .app).
        try:
            from Foundation import NSBundle  # type: ignore
            info = NSBundle.mainBundle().localizedInfoDictionary() or NSBundle.mainBundle().infoDictionary()
            if info is not None:
                info["CFBundleName"] = "Anonimizador"
        except Exception:
            pass
    elif sys.platform == "win32":
        # Icono propio en la barra de tareas (y no el de Python)
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Anonimizador.App.1")
        except Exception:
            pass

    from anonimizador.gui import ejecutar
    medir = "--medir-arranque" in args
    sys.argv = [sys.argv[0]] + [a for a in args if not a.startswith("--")]
    return ejecutar(medir_arranque=medir)


if __name__ == "__main__":
    sys.exit(main())

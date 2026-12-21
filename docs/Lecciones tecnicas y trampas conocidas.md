# Anonimizador · lecciones técnicas y trampas conocidas

Problemas reales que ya aparecieron en este proyecto. Conviene tenerlos presentes antes de tocar el código o los instaladores.

## Python 3.15 y PySide6

1. **Importaciones diferidas (PEP 810):** `lazy import x` y `lazy from . import y` no se pueden usar dentro de `try/except`.
2. **PySide6 frente a lazy import:** PySide6 sustituye `builtins.__import__`. En Python 3.15, `concurrent.futures` exporta ThreadPoolExecutor de forma diferida, así que `from concurrent.futures import ThreadPoolExecutor` devuelve un objeto `lazy_import` sin resolver ("not callable"). Solución: `from concurrent.futures.thread import ThreadPoolExecutor`.
3. **macOS 27:** no abrir diálogos directamente desde una acción de menú (usar `QTimer.singleShot(0, ...)`), y usar `QMessageBox` con `DontUseNativeDialog`, porque NSAlert puede cerrar la app en macOS 27.0.x.

## OCR

4. **Apple Vision con pyobjc 13.1:** `initWithData_options_(nsdata, None)` (no `{}`). `boundingBoxForRange_error_` y `performRequests_error_` devuelven tuplas, porque el error es un parámetro de salida.
5. **WinRT en Windows:** nunca llamar a `.get()` desde un hilo STA. Qt pone el hilo de la ventana en STA, así que todo el OCR de Windows va por un ThreadPoolExecutor de un solo hilo con `init_apartment(ApartmentType.MULTI_THREADED)`.
6. **API del OCR de Windows:** `OcrEngine.is_language_supported`, `try_create_from_language`, `try_create_from_user_profile_languages`, `max_image_dimension` (2600; hay que escalar), `recognize_async(...).get()` y `recognizer_language.language_tag`. Para la imagen: `SoftwareBitmap.create_copy_from_buffer(buf, BitmapPixelFormat.RGBA8, w, h, BitmapAlphaMode.STRAIGHT)`.
7. **Empaquetado de winrt:** el gancho de PyInstaller viene dentro del propio paquete (entry point pyinstaller40) y recoge todas las proyecciones. En Mac se excluyen winrt y pytesseract; en Windows, pyobjc.

## PDF

8. **PyMuPDF:** algunas versiones desplazaban el texto que quedaba tras redactar. La 1.28.2 está verificada, pero se mantiene una comprobación de desplazamiento con rasterizado de reserva.

## Instalador de Windows (PowerShell 5.1)

9. Guardar `instalar.ps1` en **UTF-8 con BOM**; sin BOM, PowerShell 5.1 estropea las tildes. El `.cmd` debe ir en ASCII con saltos de línea CRLF.
10. Dentro de cadenas con comillas dobles, una variable pegada a `?` o `:` forma parte del nombre (`$APP?` es la variable "APP?"). Usar `${APP}`.
11. **uv:** `UV_MANAGED_PYTHON=1` no puede convivir con `UV_PYTHON_PREFERENCE` (error de uv). Usar solo la primera, junto con `UV_PYTHON_INSTALL_DIR`, `UV_CACHE_DIR`, `UV_NO_CONFIG=1` y `uv python install --no-bin --no-registry`.
12. Definir `PYTHONUTF8=1` y `PYTHONIOENCODING=utf-8` al lanzar Python desde el instalador.
13. `Start-Process` con `-RedirectStandardOutput` necesita `$p.Handle` para poder leer `ExitCode` en PowerShell 5.1.
14. En la app compilada sin consola, `sys.stdout` es `None`: `main.py` redirige la salida a un registro y la autoprueba escribe su informe en un archivo.

## Instalador de Mac

15. **Activación cooperativa (macOS 14+):** una app abierta con `open` desde un proceso en segundo plano puede no pasar al frente. Por eso el applet pide `activate` y empieza con un `display dialog` de bienvenida; al pulsarlo, la ventana de progreso queda delante.
16. En AppleScript, `version` es palabra reservada (se usa `versionApp`).
17. Los patrones de `pkill`/`pgrep` deben ir anclados a la ruta del proyecto para no matar otros procesos.
18. Si falla el .dmg, no se deshace la instalación ya hecha. Si falla una primera instalación, se retira lo copiado.

## Proceso de trabajo

19. **Probar de verdad:** el entorno de desarrollo era Linux. El OCR de Mac y de Windows se probó con simuladores construidos a partir de las firmas reales de las librerías, pero la prueba definitiva es siempre en el equipo real. Indicar siempre qué se ha probado y qué no.
20. Antes de entregar, ejecutar las pruebas (`python -m unittest discover -s tests`) y los simuladores, y comprobar que en los ZIP no quedan carpetas de pruebas ni `__pycache__`.

## Cambios de la 1.4.0

21. En PDF, el recorte de página y la configuración de capas pueden ocultar datos que una copia directa conserva. Reconstruir las páginas de riesgo en un PDF vacío, sin importar objetos originales. Mantener separadas coordenadas de página, rotación y píxeles del render.
22. Un DNI de tamaño real ocupa menos del 8 % de un A4. No usar la cobertura como condición para ignorar una imagen. En OCR se tacha la caja de palabra completa porque los glifos no tienen todos el mismo ancho.
23. En DOCX, limpiar las propiedades visibles resulta insuficiente. Revisar la red de relaciones, XML personalizado, plantilla, comentarios, campos e imágenes. Reescribir las imágenes aunque el detector no encuentre texto.
24. Generar en un temporal del mismo volumen, volver a abrir y verificar, después hacer visible sin reemplazar. Una carpeta que no admita enlaces físicos en macOS puede impedir guardar. Elegir un disco local compatible.
25. No filtrar ruedas de PyPI solo por cp315. zxing-cpp ofrece ruedas cp312-abi3 compatibles con Python 3.15.2 convencional. No hace falta compilar C++ en el equipo del usuario.
26. En Qt capturar la configuración antes de iniciar un trabajador. Los identificadores de revisión incluyen la ruta para distinguir dos archivos homónimos. Las sugerencias sin marcar se separan de los intervalos obligatorios.
27. La prueba de una app compilada en un entorno limpio no reproduce la política de apertura del ZIP descargado. Consultar https://support.apple.com/es-es/102445 y comprobar la descarga con Finder en el equipo final.
28. Para comparar rendimiento usar el mismo equipo, versión de Tesseract, idiomas y límite de hilos. Ejecutar las mediciones de forma secuencial. Los trabajos de OCR simultáneos distorsionan los tiempos.

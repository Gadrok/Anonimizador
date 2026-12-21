# Anonimizador · historial de cambios

Resumen de la evolución del proyecto, de la más antigua a la más reciente.

## Versiones iniciales (hasta la 1.2.0, noviembre de 2026)

- **Primera versión para Mac:** app con interfaz gráfica básica, agradable y minimalista que quita teléfonos, DNI, direcciones, nombres y apellidos, y cualquier dato personal relevante para la LOPD. Funciona también con PDF escaneados mediante el OCR de Apple (Vision).
- **Corrección del OCR de Apple Vision:** el error "NSInvalidArgumentException: key does not exist" se debía a pasar un diccionario de opciones vacío; ahora se pasa `None`, con alternativas de reserva.
- **Versión para Windows (.exe)** con el código fuente incluido y una guía para verificar que no es dañina (VERIFICACION.txt). OCR integrado de Windows y Tesseract como reserva.
- **Botón de créditos** "Creado por Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena", con un diálogo Acerca de que muestra la versión, igual que en la app de procesos selectivos para Mac.
- **Pruebas forenses:** se comprobó que los datos se borran de verdad y no solo se tapan. A raíz de ellas se corrigieron fugas en Word (imágenes incrustadas, texto alternativo, enlaces mailto y autores en people.xml) y la lectura de IBAN deformados por el OCR.
- **1.2.0:** Python 3.13, instalación en Mac con `instalar.command` desde Terminal, y el Python del propio equipo.

## 1.3.0 · modernización

- Python 3.15.2 aislado con uv dentro de la carpeta del proyecto. Dependencias actualizadas (PySide6 6.12, PyMuPDF 1.28.2, Pillow 13, spaCy 3.8.18, pyobjc 13.1) y fijadas con huellas SHA-256.
- Arranque más rápido con importaciones diferidas (PEP 810): la ventana aparece primero y lo pesado se prepara en segundo plano. Hasta ver la ventana: 0,57 s en la 1.2.0, 0,17 s desde el código y 0,22 s compilada (medido en el entorno de desarrollo).
- Compilación con PyInstaller en modo carpeta, sin UPX.
- Mac: instalador "Instalar Anonimizador.app" sin Terminal, con ventana de progreso, instalación atómica en Aplicaciones, registro en Launchpad y Spotlight, firma local e imagen de disco .dmg. LEEME con los pasos de firma y notarización (sin ejecutarlos).
- macOS 27: diálogos diferidos fuera de los menús y cuadros de mensaje dibujados por Qt (el NSAlert nativo puede cerrar la app en macOS 27.0.x).
- Autoprueba integrada (`--autoprueba`) y pruebas de regresión frente a la 1.2.0: resultados idénticos.
- Windows: construcción con `construir_exe.bat` (sustituido después en la 1.3.2).
- Entrega en dos ZIP separados (macOS y Windows) con LEEME y tabla de tiempos de arranque.

## 1.3.1 · OCR por plataforma

- Corregido "Comprobar el OCR" en Windows: Windows no permite esperar al OCR desde el hilo de la ventana (STA). Todo el OCR de Windows pasa ahora por un hilo propio en modo MTA.
- Corregido un fallo de compatibilidad entre las importaciones diferidas de Python 3.15 y PySide6 (`'lazy_import' object is not callable` al importar ThreadPoolExecutor).
- Pruebas nuevas (`tests/test_ocr_plataformas.py`) con simuladores fieles a las librerías reales: Windows usa su OCR y Mac usa Apple Vision.

## 1.3.2 · instalador de Windows con ventana

- Nuevo instalador de Windows igual que el de El Apremiador: "Instalar Anonimizador.cmd" abre una ventana con barra de progreso y hace todo (uv y Python dentro de la carpeta, librerías, compilación, autoprueba, instalación, accesos, entrada en Configuración > Aplicaciones con desinstalador, ZIP versionado, notificación, vuelta atrás si falla y registro).
- La autoprueba informa del idioma del OCR de Windows y, si no hay OCR, omite los escaneados en lugar de fallar. También comprueba que las copias no conservan metadatos identificativos.
- El .exe lleva en Propiedades > Detalles la versión y los créditos.
- Correcciones del instalador tras probarlo en el PC del autor:
  - uv rechazaba tener a la vez `UV_MANAGED_PYTHON` y `UV_PYTHON_PREFERENCE`; se dejó solo la primera.
  - En PowerShell, `$APP?` dentro de una cadena se interpreta como una variable llamada "APP?"; se cambió por `${APP}?`.
  - Los mensajes de error muestran el motivo real que da el programa.
  - Python escribe en UTF-8 para que las tildes no rompan la autoprueba.
  - El instalador se niega a trabajar con los archivos del ZIP sueltos en el Escritorio o en Documentos.

## 1.3.3 · ventana visible del instalador de Mac

- En macOS 14 y posteriores, una app abierta por otra en segundo plano puede quedar detrás de las demás ventanas, y parecía que todo se hacía en segundo plano. Ahora el instalador empieza con una bienvenida (créditos, explicación y botones Instalar y Cancelar), pide ponerse delante y no empieza hasta que se pulsa Instalar. El aviso final sale antes de abrir la app.
- Se retiraron unas carpetas de pruebas que se habían colado en la carpeta del instalador de Mac.
- La app no cambia: mismos resultados que la 1.3.2. Windows solo cambia el número de versión y el LEEME.

## 1.4.0 (diciembre de 2026)

* El instalador de Mac parte de un AppleScript legible, prepara la ventana en el propio Mac y repite la autoprueba instalada. Windows comprueba la red, usa los certificados del sistema y respeta el proxy configurado cuando está disponible. Las descargas de uv tienen huellas fijadas.
* GitHub Actions genera ambos ZIP y un portátil de Windows. La versión se toma de app/anonimizador/__init__.py. El fichero de verificación distingue la compilación local del portátil.
* La salida se escribe y verifica antes de publicarla sin reemplazar archivos. Se comprueba que el original coincida con el analizado. Las copias reciben nombres neutros por defecto.
* PDF con recortes, capas, dibujos o imágenes se reconstruyen desde la vista renderizada. El OCR revisa también un DNI de tamaño real. Las páginas uniformes evitan cuatro pasadas de OCR.
* Word depura propiedades personalizadas, miniaturas, cambios, comentarios, plantillas, relaciones externas y XML de formularios. Las imágenes se vuelven a codificar aunque no tengan tachados. Se rechazan las que no se pueden revisar.
* Nuevas detecciones de vías con partículas, nombres desconocidos ante dos apellidos, DNI mal leídos, CSV, QR y registro de personal. Las excepciones solo protegen el fragmento coincidente. Se añaden propuestas opcionales para revisar rostros, firmas, sellos y datos sensibles.
* XLSX y ODT generan documentos nuevos con valores visibles y párrafos respectivamente. La revisión agrupa por archivo, permite filtrar y muestra contexto y vista previa. Se respeta el tema oscuro al arrancar.
* Se conserva la referencia histórica. En el informe de prueba se añade la ocultación de 13067431776347152711 como [CÓDIGO]. Se comparan por separado las variantes conocidas de Tesseract. El control de residuos se mantiene.

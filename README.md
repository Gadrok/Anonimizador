# Anonimizador

**Autor y propietario:** Fernando Jesús Hernández Ruiz, Técnico de Administración General (TAG), Sección de Recursos Humanos, Ayuntamiento de Benalmádena (Málaga).
**Versión actual:** 1.4.0 (diciembre de 2026), para macOS y para Windows.
**Idioma de trabajo:** español (código, comentarios, interfaz, documentación y conversación).


## Contenido del repositorio

Un único código fuente para las dos plataformas. Los paquetes de entrega se generan con `empaquetar.sh`.

```
app/, tests/, anonimizador.spec, pyproject.toml, .python-version    Comunes (código, pruebas, compilación)
requirements.txt, requirements-macos.lock                           Dependencias de Mac
requirements-windows.txt, requirements-windows.lock                 Dependencias de Windows
requirements-build.txt                                              PyInstaller
instalador/compilar.sh, instalador/instalador.applescript           Instalador de Mac (trabajo y ventana)
macos/Instalar Anonimizador.applescript                             Entrada desde el Editor de Scripts
firma/                                                              Firma y notarización opcionales en Mac
instalar.ps1, Instalar Anonimizador.cmd, instalador/instalador.ico  Instalador de Windows
LEEME.txt, LEEME-WINDOWS.txt, VERIFICACION.txt                      Documentación que va en cada paquete
docs/                                                               Historial de cambios y lecciones técnicas
empaquetar.sh                                                       Genera paquetes/Anonimizador-<versión>-macOS.zip y -Windows.zip
```

**Generar los paquetes** (con Bash y Python 3): `bash empaquetar.sh`. Crea en `paquetes/` los dos ZIP con la misma estructura que las entregas: en Mac, "Instalar Anonimizador.applescript", "Proyecto" y LEEME; en Windows, la carpeta del proyecto con "Instalar Anonimizador.cmd".

**Instalar en Windows directamente desde el repositorio:** descargar el repositorio (Code > Download ZIP), descomprimirlo en una carpeta propia (por ejemplo `C:\Anonimizador`) y abrir "Instalar Anonimizador.cmd".

**Pruebas:** `python -m unittest discover -s tests` (con el entorno de Python 3.15 del proyecto).

---

## 1. Qué es y para qué sirve

El Anonimizador es una aplicación de escritorio propia, local y sin conexión a internet, que quita los datos personales de documentos antes de compartirlos o de usarlos con herramientas en la nube. Nace de una necesidad de protección de datos (RGPD y LOPDGDD) en el trabajo diario de una sección de Recursos Humanos municipal: expedientes, listas de admitidos, alegaciones de procesos selectivos, escritos de empleados, etc.

Principio rector: **ningún documento sale del equipo**. Todo el análisis, el OCR y la generación de la copia se hacen en local.

### Datos que detecta y oculta

| Clave | Categoría | Marcador en Word y texto | Activa por defecto |
|---|---|---|---|
| nombre | Nombres y apellidos | [NOMBRE] | Sí |
| dni | DNI, NIE y pasaporte | [DNI] | Sí |
| telefono | Teléfonos | [TELÉFONO] | Sí |
| email | Correos electrónicos | [EMAIL] | Sí |
| direccion | Direcciones y códigos postales | [DIRECCIÓN] | Sí |
| banco | Cuentas bancarias (IBAN) y tarjetas | [CUENTA] | Sí |
| nss | Nº de Seguridad Social | [NSS] | Sí |
| nacimiento | Fechas de nacimiento | [FECHA NAC.] | Sí |
| matricula | Matrículas de vehículos | [MATRÍCULA] | Sí |
| ip | Direcciones IP | [IP] | Sí |
| csv | Código seguro de verificación y QR | [CÓDIGO] | Sí |
| nrp | Número de registro de personal | [NRP] | Sí |
| sensible | Indicaciones de salud, discapacidad y afiliación sindical | [SENSIBLE] | No, propuesta para revisar |
| cara | Rostros con Apple Vision o Windows FaceAnalysis | Píxeles | No |
| firma | Zonas de firma y sellos de color | Píxeles | No, propuesta para revisar |
| fecha | Todas las fechas | [FECHA] | No |
| personalizado | Términos que añade el usuario | [OCULTO] | Sí |

### Formatos que admite

- **PDF digital:** el texto se elimina de verdad del archivo (redacción real con PyMuPDF, no un simple recuadro encima) y se dibuja un recuadro negro. Las imágenes incrustadas (por ejemplo, un DNI escaneado dentro del PDF) se leen con OCR y se borran los píxeles afectados.
- **PDF escaneado e imágenes (JPG, PNG…):** OCR, tachado sobre la imagen y, opcionalmente, una capa de texto invisible seleccionable. Detecta páginas giradas. Elimina los metadatos EXIF de las fotos.
- **Word (.docx) y texto (.txt):** sustitución por marcadores ([NOMBRE], [DNI]…). En Word también revisa con OCR las imágenes incrustadas, el texto alternativo de las imágenes, los enlaces mailto, el control de cambios, los comentarios y los autores de people.xml.
- **Excel (.xlsx)** crea un libro nuevo con nombres de hoja neutros y valores visibles como texto. Descarta filas, columnas y hojas ocultas, imágenes, comentarios, formatos, enlaces y fórmulas. Si una fórmula carece de valor almacenado, la celda queda vacía. Revisa las fechas, los importes y los ceros iniciales.
- **OpenDocument (.odt)** reconstruye los párrafos del cuerpo sin maquetación, imágenes, cabeceras ni estilos. Para conservar el aspecto de una hoja de cálculo o de un documento complejo, exporta a PDF antes de analizar.
- **Metadatos:** las copias salen sin autor, programa, título, asunto, palabras clave, comentarios, empresa, responsable, XMP, enlaces ni adjuntos.

La aplicación lee el original, compara su huella antes y después y verifica la copia cerrada en una carpeta temporal. Solo entonces reserva un nombre libre sin sobrescribir. Por defecto la ventana propone `Documento_anonimizado`. Puedes conservar el nombre original con el sufijo desde Opciones avanzadas. Evita carpetas sincronizadas cuando trabajes con datos confidenciales.

### Flujo de uso (interfaz gráfica minimalista, PySide6)

1. Arrastrar uno o varios documentos (o una carpeta) a la ventana.
2. Elegir las categorías (botones conmutables) y pulsar **Analizar**.
3. **Revisión:** filtra por archivo, dato o categoría. Selecciona para leer contexto. Doble clic para recorrer las coincidencias, con recuadro en PDF e imágenes. Desmarca una fila o un documento para dejarlo visible. Puedes añadir términos.
4. **Generar documentos anonimizados** y abrir el resultado o mostrarlo en Finder o en el Explorador.

**Opciones avanzadas:** "Ocultar siempre" (textos que se tachan en todos los documentos), "No ocultar nunca" (por ejemplo, cargos públicos que firman en el ejercicio de sus funciones), "Forzar OCR" (PDF escaneados con una capa de texto mala), carpeta de salida y **Comprobar el OCR** (diagnóstico del motor de OCR del equipo; el resultado se copia al portapapeles).

**Créditos (requisito obligatorio):** la ventana muestra un pie "Creado por Fernando Jesús Hernández Ruiz · Técnico de Administración General · Ayuntamiento de Benalmádena", que abre el diálogo **Acerca de** con versión, fecha y autoría. También aparece en el menú Ayuda, en la información del .app de Mac, en las propiedades del .exe de Windows (Detalles) y en los instaladores.

**Limitaciones.** Un nombre aislado, una dirección incompleta, un rostro, un código dañado o un dato mal leído pueden escapar. Firmas y sellos se estiman por proximidad a una etiqueta o por la tinta de color. Las propuestas de datos sensibles se basan en palabras clave. Revisa y marca las que procedan. La verificación comprueba hallazgos activos, metadatos conocidos y el interior de las cajas de OCR. No certifica el anonimato. Revisa la copia antes de compartirla.


---

## 2. Arquitectura técnica

**Lenguaje y entorno:** Python 3.15.2, gestionado con **uv 0.13.10**. Python y las librerías se descargan aislados dentro de la carpeta del proyecto. No se usa el Python del sistema, ni el de Homebrew, ni el PATH, ni el registro de Windows.

**Librerías principales:**

| Librería | Versión | Uso |
|---|---|---|
| PySide6 Essentials | 6.12 | Interfaz gráfica (Qt). En macOS requiere macOS 14 o posterior |
| PyMuPDF | 1.28.2 | Lectura, redacción real y guardado de PDF |
| Pillow | 13 | Imágenes, tachado y EXIF |
| zxing-cpp | 3.2.2 | QR legibles en el propio equipo |
| openpyxl | 3.1.5 | Lectura y reconstrucción del libro de Excel |
| python-docx y lxml | 1.2 y 6.2 | Word |
| spaCy + es_core_news_md | 3.8.18 y 3.8.0 | Modelo de lenguaje para detectar nombres de persona |
| pyobjc Vision y Quartz | 13.1 | OCR de Apple Vision (solo Mac) |
| winrt (Windows.Media.Ocr y otros) | 4.2.1 | OCR integrado de Windows (solo Windows) |
| pytesseract | 0.3.13 | OCR de reserva en Windows si Tesseract está instalado |
| PyInstaller | 6.22.3 | Compilación en modo carpeta (onedir), sin UPX |

Las dependencias van fijadas con versiones exactas y huellas SHA-256 en `requirements-macos.lock` y `requirements-windows.lock` (`uv pip sync --require-hashes`).

### Estructura del código

```
app/
  main.py                      Arranque, opciones --autoprueba, --diagnostico, --medir-arranque, registro de errores
  anonimizador/
    __init__.py                Versión, fecha, autor, cargo y organismo
    categorias.py              Categorías y marcadores (módulo ligero para el arranque)
    detector.py                Reglas: DNI/NIE con letra de control, IBAN con dígito de control, teléfonos,
                               correos, direcciones, NSS, fechas, matrículas, IP; nombres con spaCy + listas
    nombres.py                 Listas de nombres, apellidos y palabras que se ignoran
    ocr.py                     Motores de OCR: Apple Vision (Mac), Windows.Media.Ocr (Windows), Tesseract (reserva)
    documentos.py              Abrir, detectar, tachar y guardar PDF, imágenes, Word y texto; limpieza de metadatos
    oficina.py                 Exportación de valores y párrafos en XLSX y ODT
    visuales.py                Detección local de QR y zonas para revisar
    verificacion.py            Lectura posterior, metadatos, texto y píxeles
    gui.py                     Ventana (PySide6): selección, revisión, resultado, opciones, Acerca de
    diagnostico.py             "Comprobar el OCR"
    autoprueba.py              Autoprueba integrada frente a una referencia (9 documentos)
    recursos/                  Iconos, check.png y autoprueba/ (documentos de prueba + referencia.json)
tests/
  test_regresion.py            Compara con golden_1.2.0.json (13 documentos): mismos datos, mismo texto, sin rastros
  test_ocr_plataformas.py      Comprueba que Windows usa su OCR y Mac usa Vision (con simuladores)
  simuladores/                 Versiones simuladas de winrt y pyobjc construidas con las firmas reales
  golden_1.2.0.json, fixtures/, referencia.py, comparar.py
anonimizador.spec              Especificación de PyInstaller (por plataforma; en Windows incluye la ficha de versión del .exe)
pyproject.toml, .python-version (3.15.2)
```

### Decisiones de diseño importantes

- **Arranque rápido:** se usan las importaciones diferidas de Python 3.15 (PEP 810, `lazy import`). La ventana aparece primero y el motor de OCR, PyMuPDF y el modelo de lenguaje se preparan en segundo plano (unos 1,6 s) mientras el usuario ya puede usar la app.
- **OCR por plataforma:** en Mac, Apple Vision; en Windows, el OCR integrado (Windows.Media.Ocr), con español si está instalado y, si no, los idiomas del perfil; Tesseract solo como reserva. Cada paquete lleva únicamente su motor.
- **Windows y WinRT:** todas las llamadas al OCR de Windows pasan por un hilo propio en modo MTA ("ocr-windows"), porque Qt pone el hilo de la ventana en STA y WinRT no permite esperar (`.get()`) desde un hilo STA.
- **Redacción real de PDF:** tras redactar se comprueba que el texto restante no se ha desplazado; si lo hubiera hecho, la página se rasteriza como medida de seguridad.
- **macOS 27:** los diálogos de los menús se abren con `QTimer.singleShot(0, ...)` y los cuadros de mensaje usan `QMessageBox` con `DontUseNativeDialog`, porque el NSAlert nativo puede cerrar la app en macOS 27.0.x.
- **Autoprueba integrada:** `Anonimizador --autoprueba [archivo]` procesa 9 documentos y compara con `referencia.json`; escribe "AUTOPRUEBA SUPERADA" o "AUTOPRUEBA FALLIDA". Si el equipo no tiene OCR, omite los escaneados en lugar de fallar. Los instaladores la exigen antes de instalar.

---

## 3. Instaladores (requisito: doble clic, sin Terminal ni consola)

### macOS con el Editor de Scripts

Abre "Instalar Anonimizador.applescript" y pulsa ▶. El lanzador copia el proyecto a `~/Library/Application Support/Anonimizador/proyecto`, compila en el propio Mac un applet de AppleScript (`osacompile`) y lo abre. El applet muestra una **bienvenida** (créditos, explicación y botones Instalar y Cancelar) y después una **ventana con barra de progreso** mientras `instalador/compilar.sh` trabaja en segundo plano.

Pasos de compilar.sh: comprobar el Mac, descargar uv (con huella SHA-256), descargar Python 3.15.2, crear el entorno, instalar componentes, autoprueba desde el código, compilar con PyInstaller, autoprueba de la app compilada, firma local (ad hoc), instalación atómica en Aplicaciones (conservando ajustes), registro en Launchpad y Spotlight, e imagen de disco `.dmg`. La versión anterior se conserva hasta que la nueva supera la autoprueba instalada. El .dmg se crea después y su fallo se comunica aparte.

Registros: `~/Library/Logs/Anonimizador-instalador.log` (instalación) y `~/Library/Logs/Anonimizador.log` (app).
Firma y notarización con certificado Developer ID: documentadas en `firma/firmar_y_notarizar.sh`, pero **no se hacen** salvo que el autor lo pida.

### Windows: "Instalar Anonimizador.cmd" + "instalar.ps1"

Diseño copiado del instalador de otra app del autor, **El Apremiador**, que es el que le gusta. El .cmd (ASCII, CRLF) solo lanza `instalar.ps1` con PowerShell oculto. `instalar.ps1` (UTF-8 con BOM, PowerShell 5.1) tiene dos partes:

- **Ventana WinForms** (560 x 330, preparada para pantallas con escalado): título, créditos, explicación, casilla "Crear también un acceso en el escritorio", barra de progreso, tiempo transcurrido, botones Instalar, Cancelar y Ver registro, notificación al terminar y apertura de la app.
- **Trabajador en segundo plano**, que comunica el progreso con un archivo de texto (`PASO|n|total|texto`, `FIN|OK|ruta|avisos`, `FIN|ERROR|mensaje`, `FIN|CANCELADO`) y atiende la cancelación con un archivo señal.

Los 10 pasos son: comprobar el equipo (Windows 10 1809+, 64 bits, 3 GB libres, aviso si está en OneDrive y rechazo si los archivos del ZIP están sueltos en el Escritorio o en Documentos), uv 0.13.10 con huella SHA-256, Python 3.15.2 (`--no-bin --no-registry`), librerías, autoprueba desde el código con informe del idioma del OCR, compilación, autoprueba del .exe y tiempo de arranque, instalación atómica en `%LOCALAPPDATA%\Programs\Anonimizador` (con `.instalando` y `.anterior`, comprobación final y vuelta atrás si falla), accesos en el menú Inicio y en el escritorio con entrada en Configuración > Aplicaciones (con `desinstalar.ps1`), y un ZIP versionado "Anonimizador <versión> (Windows).zip".

Ajustes en `HKEY_CURRENT_USER\Software\Anonimizador` (se conservan). Registros en `%LOCALAPPDATA%\Anonimizador\Logs\ultima-instalacion.log`.
Uso avanzado: `instalar.ps1 -SoloCompilar -SinVentana` y `instalar.ps1 -Desinstalar`.

---

## 4. Pruebas y verificación

- `python -m unittest discover -s tests`: regresión frente a los 13 documentos históricos, pruebas forenses y simuladores. Se exige ocultar además el CSV del informe. Se admiten cuatro lecturas concretas de Tesseract ya observadas con la 1.3.3. El archivo golden_1.2.0.json permanece intacto.
- `tests/simuladores/probar_plataforma.py <win|mac> <app> [--con-tesseract] [--falla]`: simula Windows o Mac y ejecuta la autoprueba con ese motor.
- **Pruebas forenses** (hechas en su momento): se comprobó con extracción de texto, búsqueda en el binario, capas, metadatos y EXIF que los datos se **borran** y no solo se tapan.
- `VERIFICACION.txt` (Windows) explica cómo comprobar que la app no es dañina: no hace conexiones a internet ni borra archivos del usuario (con las búsquedas `Select-String` para comprobarlo).

---

## 5. Requisitos y preferencias del autor (respetar siempre)

1. Hablar y escribir **siempre en español**, también en nombres de archivos, rótulos y descripciones.
2. **Créditos obligatorios** en la ventana, en Acerca de, en la información de la app y en los instaladores: "Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena".
3. Instalación con **doble clic, sin Terminal ni consola**, con ventana de progreso visible. El modelo de referencia en Windows es el instalador de El Apremiador.
4. **Python 3.15** gestionado con uv, aislado dentro de la carpeta del proyecto.
5. Los documentos que genere la app (y cualquier documento que se le entregue) **sin metadatos** que permitan asociarlos a una IA (autor, creador, productor, XMP).
6. En los textos, **no usar rayas ni guiones como signo de puntuación** ni para incisos: usar paréntesis y comillas rectas " ".
7. **Al terminar cualquier cambio, entregar siempre las dos versiones (macOS y Windows)** en paquetes ZIP separados, con la versión en el nombre, aunque solo haya cambiado una. Cada corrección sube el número de versión (1.3.4, 1.3.5…).
8. Cada entrega lleva un LEEME corto con novedades y una explicación honesta de **qué se ha probado y qué no**.
9. Respuestas técnicas, directas, estructuradas y orientadas a resultados.

---

## 6. Validación y entrega

Consulta [el estándar de instalación](docs/Estándar%20del%20instalador.md) y [las notas de entrega](docs/Entrega.md). La compilación de cada sistema utiliza su propio archivo de dependencias con huellas. GitHub Actions ejecuta la autoprueba local y compilada, las pruebas forenses y el empaquetado. Una etiqueta que coincida con la versión publica ambos instaladores y la carpeta portátil de Windows.

El instalador antiguo de macos/ se conserva como plantilla histórica para no borrar archivos. No se distribuye. Descarga los ZIP de la publicación, no el archivo automático de código fuente.

Las pruebas de GitHub no reproducen la cuarentena de la descarga en Finder, el proxy del trabajo, el escritorio del usuario ni la actualización de una instalación real. Estas comprobaciones siguen pendientes en los equipos de destino.

## Instaladores y comprobaciones

Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena

* **macOS**. Descomprime el ZIP de macOS, abre "Instalar Anonimizador.applescript" en el Editor de Scripts y pulsa ▶. La ventana y la aplicación se compilan localmente. La firma local no es una notarización de Apple.
* **Windows**. Extrae el ZIP de Windows completo y abre "Instalar Anonimizador.cmd". Instala para tu usuario y ofrece un acceso en el escritorio.
* **Windows portátil**. Si Informática lo autoriza, extrae el ZIP Windows-portatil y abre Anonimizador.exe dentro de su carpeta. No necesitas descargar Python.

Los instaladores necesitan Internet para compilar. La aplicación procesa los documentos en el equipo sin conexión. Comprueba los ZIP con SHA256SUMS.txt. Los informes indican el motor y el idioma utilizados durante la autoprueba en GitHub.

## Cambios de privacidad

Las copias usan nombres neutros y se verifican antes de aparecer en la carpeta de destino. Se revisan las imágenes pequeñas de PDF, se reconstruyen las páginas con capas o recortes y se depuran las propiedades e imágenes de Word. Se amplía la detección de direcciones, nombres, DNI con errores de OCR, números de registro de personal, códigos de verificación y QR.

La revisión agrupa por documento y permite filtrar, leer contexto y recorrer las coincidencias. Activa los rostros si los necesitas. Las zonas de firma, los sellos y los datos sensibles son aproximaciones opcionales que debes revisar y marcar. Excel exporta valores visibles como texto y ODT conserva párrafos del cuerpo. Para mantener la maquetación, convierte a PDF antes del análisis.

## Antes de compartir documentos

Prueba primero con datos ficticios. El control de salida no garantiza que el detector haya encontrado todos los datos. Abre cada copia y comprueba el texto seleccionable, las imágenes y los nombres de archivo. Quedan por validar la apertura desde la descarga en Finder, el proxy y las políticas del trabajo, el OCR en español de Windows, la actualización, la cancelación y la restauración en los equipos finales.

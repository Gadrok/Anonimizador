# Estándar del instalador de escritorio

La carpeta de entrega contiene un LEEME corto, VERIFICACION.txt, el lanzador y el proyecto. El nombre del ZIP combina aplicación, versión y sistema. La versión procede de la constante del módulo principal. El empaquetado lee esa constante para nombrar los ZIP y el instalador para rotular las ventanas. PyInstaller la incorpora a los metadatos. La etiqueta de publicación debe coincidir con ella.

En Anonimizador, el crédito que debe aparecer en la bienvenida, Acerca de y los metadatos de los ejecutables es "Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena".

## Estructura y ejecución

| Elemento | macOS | Windows |
|---|---|---|
| Entrada | Script de texto junto a Proyecto, botón ▶ | CMD en la raíz, PowerShell 5.1 |
| Preparación | preparar.sh copia el proyecto y compila el applet con osacompile | instalar.ps1 abre WinForms y crea un trabajador oculto |
| Trabajo | compilar.sh | instalar.ps1 con Trabajador |
| Estado | .instalacion/estado.txt | archivo temporal por ejecución |
| Instalación sin interfaz para CI | bash instalador/compilar.sh --solo-compilar | .\instalar.ps1 -SoloCompilar -SinVentana |
| Registro | ~/Library/Logs/Anonimizador-instalador.log | %LOCALAPPDATA%\Anonimizador\Logs\ultima-instalacion.log |

La aplicación descargada sin notarizar puede quedar bloqueada. En Mac el usuario abre texto legible en el Editor de Scripts y decide ejecutarlo. La ventana se compila localmente y se firma en ese Mac. No se desactiva Gatekeeper. El doble clic directo sobre una aplicación distribuida requiere estudiar la firma y la notarización por separado.

## Ventanas y mensajes

1. Bienvenida en primer plano con nombre, versión, créditos, destino, descarga inicial, tiempo orientativo y conservación de ajustes. Botones "Instalar" y "Cancelar". Windows permite elegir el acceso en el escritorio.
2. Progreso visible y cancelable, con el nombre de la tarea. Windows muestra tiempo y animación durante librerías y compilación. Mac usa porcentajes estimados. La ventana lee el estado sin bloquearse.
3. Al fallar, indicar la operación y cómo abrir el registro. Distinguir cancelación del usuario, error y cierre inesperado del trabajador. No presentar el éxito antes de la autoprueba.
4. Al terminar, confirmar y abrir. En Mac mostrar el aviso antes de iniciar la app y ofrecer "Mostrar imagen de disco". Un fallo al crear el .dmg posterior se informa sin retirar la instalación comprobada.

## Protocolo

Una línea UTF-8 por evento. El trabajador añade líneas y la interfaz lee las completas. Reservar la barra vertical y los saltos de línea como delimitadores.

~~~
PASO|n|total|texto
FIN|OK|ruta|detalle
FIN|ERROR|mensaje
FIN|CANCELADO
~~~

Mac envía porcentajes sobre 100 y la ruta del .dmg en detalle. La cancelación envía TERM y queda registrada como error de cancelación. Windows envía el ordinal sobre diez pasos (siete al compilar únicamente), avisos en detalle y FIN|CANCELADO cuando detecta la señal de cancelación.

## Comprobaciones antes de distribuir

* Validar sistema, espacio, red y carpeta. Aislar Python, caché y entorno. Verificar el paquete de uv con una huella fijada y sincronizar las dependencias con hashes.
* Exigir autoprueba desde el código y desde la compilación. Conservar un informe nuevo por ejecución. No confundir la ausencia de OCR con una prueba de escaneados superada.
* Copiar en un destino provisional del mismo volumen, apartar la versión anterior, colocar la nueva y repetir la autoprueba. Si falla, restaurar la anterior. Conservar los ajustes.
* Crear accesos y registro de desinstalación solo para el usuario en Windows. En Mac registrar en LaunchServices y generar el .dmg. Documentar qué carpetas quedan.
* Probar una instalación limpia, actualización, cancelación, restauración y desinstalación. Descargar el ZIP con el navegador en el equipo final para incluir los avisos del sistema. Probar rutas con espacios y tildes.
* En GitHub Actions, compilar y probar por sistema, generar ZIP con empaquetar.sh y conservar informes. Publicar los dos instaladores, el portátil de Windows y las huellas juntos solo si pasan ambos trabajos y la etiqueta coincide.

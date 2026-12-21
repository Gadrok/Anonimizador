-- Fernando Jesús Hernández Ruiz, Técnico de Administración General, Ayuntamiento de Benalmádena
-- Pulsa ▶ en el Editor de Scripts. La bienvenida aparecerá en una ventana propia.
on run
	try
		tell application "Script Editor" to set ruta to path of front document
		set carpeta to do shell script "/usr/bin/dirname " & quoted form of ruta
		set preparar to carpeta & "/Proyecto/instalador/preparar.sh"
		do shell script "/bin/bash " & quoted form of preparar
	on error mensaje
		display alert "No se pudo preparar Anonimizador" message ("Extrae todo el ZIP y abre el script junto a la carpeta Proyecto." & return & mensaje) as critical
	end try
end run

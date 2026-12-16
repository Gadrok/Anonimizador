-- Instalador del Anonimizador.
-- "Instalar Anonimizador.app" compila este script en el propio Mac (osacompile) y lo abre:
-- muestra una bienvenida con los créditos y el botón Instalar y, después, una ventana con
-- barra de progreso mientras compilar.sh trabaja en segundo plano.
-- macOS 14 y posteriores no siempre traen al frente una app abierta por otra: por eso el
-- instalador pide activarse y espera a que pulses Instalar antes de empezar (al pulsar, la
-- ventana de progreso queda delante).

property rutaProyecto : "@@PROYECTO@@"
property rutaLog : "@@LOG@@"
property versionApp : "@@VERSION@@"

on run
	set estado to rutaProyecto & "/.instalacion/estado.txt"
	set script_compilar to rutaProyecto & "/instalador/compilar.sh"
	set pid to ""
	set titulo to "Instalando Anonimizador " & versionApp
	try
		-- Bienvenida (como en Windows): créditos, qué va a hacer y botón Instalar
		my traerAlFrente()
		set bienvenida to "Anonimizador " & versionApp & return & return & ¬
			"Creado por Fernando Jesús Hernández Ruiz" & return & ¬
			"Técnico de Administración General, Ayuntamiento de Benalmádena" & return & return & ¬
			"Se descargará Python 3.15 en una carpeta propia, se compilará la app, se comprobará (también el OCR de Apple) y se instalará en Aplicaciones. La primera vez tarda unos minutos; las siguientes, menos." & return & return & ¬
			"Tus ajustes se conservan. Si algo falla, no se cambia nada."
		display dialog bienvenida buttons {"Cancelar", "Instalar"} default button "Instalar" cancel button "Cancelar" with title ("Instalar Anonimizador " & versionApp) with icon note
		my traerAlFrente()
		set progress total steps to 100
		set progress completed steps to 0
		set progress description to titulo
		set progress additional description to "Preparando…"
		do shell script "mkdir -p " & quoted form of (rutaProyecto & "/.instalacion") & " && : > " & quoted form of estado
		set orden to "cd " & quoted form of rutaProyecto & " && /usr/bin/nohup /bin/bash " & quoted form of script_compilar & " > /dev/null 2>&1 & echo $!"
		set pid to do shell script orden
		set ultimaLinea to ""
		set sinProceso to 0
		repeat
			delay 0.5
			set linea to ""
			try
				set linea to do shell script "tail -n 1 " & quoted form of estado
			end try
			if linea is not ultimaLinea then
				set ultimaLinea to linea
				set partes to my trocear(linea, "|")
				set tipo to item 1 of partes
				if tipo is "PASO" and (count of partes) ≥ 3 then
					set progress completed steps to (item 2 of partes) as integer
					set progress additional description to (item 3 of partes)
				else if tipo is "FIN" and (count of partes) ≥ 3 then
					if (item 2 of partes) is "OK" then
						set progress completed steps to 100
						set progress additional description to "Instalación terminada"
						set rutaApp to item 3 of partes
						set rutaDmg to ""
						if (count of partes) ≥ 4 then set rutaDmg to item 4 of partes
						my terminarBien(rutaApp, rutaDmg)
						return
					else
						error (item 3 of partes) number 1000
					end if
				end if
			end if
			-- el proceso de compilación ya no existe y no ha escrito el final
			set vivo to do shell script "kill -0 " & pid & " 2>/dev/null && echo si || echo no"
			if vivo is "no" then
				set sinProceso to sinProceso + 1
				if sinProceso > 4 then error "La instalación se ha detenido de forma inesperada." number 1001
			end if
		end repeat
	on error mensaje number numero
		if numero is -128 and pid is "" then
			-- Cancelar en la bienvenida: no se ha empezado nada
			return
		end if
		if numero is -128 then
			-- botón Detener de la ventana de progreso: el script restaura lo anterior y termina
			if pid is not "" then do shell script "kill -TERM " & pid & " 2>/dev/null; true"
			set mensaje to "Has cancelado la instalación. No se ha cambiado nada en tu Mac."
		end if
		set progress additional description to "No se ha podido completar la instalación"
		set textoAlerta to mensaje & return & return & "El detalle está en el registro:" & return & rutaLog
		my traerAlFrente()
		set botones to {"Ver registro", "Cerrar"}
		set respuesta to display alert "No se ha podido instalar Anonimizador" message textoAlerta as critical buttons botones default button "Cerrar"
		if button returned of respuesta is "Ver registro" then
			do shell script "open -a Console " & quoted form of rutaLog & " || open -t " & quoted form of rutaLog
		end if
	end try
end run

on terminarBien(rutaApp, rutaDmg)
	set tituloAviso to "Anonimizador " & versionApp & " instalado"
	try
		display notification "La app ya está en Aplicaciones, Launchpad y Spotlight." with title tituloAviso sound name "Glass"
	end try
	-- primero el aviso final (delante) y después se abre la app
	my traerAlFrente()
	if rutaDmg is "" then
		set texto to "Anonimizador " & versionApp & " está instalado en Aplicaciones." & return & return & "No se ha podido crear la imagen de disco (.dmg); el detalle está en el registro:" & return & rutaLog
		display dialog texto buttons {"Abrir Anonimizador"} default button "Abrir Anonimizador" with title "Instalación terminada" with icon note giving up after 120
	else
		set texto to "Anonimizador " & versionApp & " está instalado en Aplicaciones, Launchpad y Spotlight." & return & return & "También se ha creado una imagen de disco para reinstalarlo o pasarlo a otro Mac:" & return & rutaDmg
		set respuesta to display dialog texto buttons {"Mostrar imagen de disco", "Abrir Anonimizador"} default button "Abrir Anonimizador" with title "Instalación terminada" with icon note giving up after 120
		if button returned of respuesta is "Mostrar imagen de disco" then
			do shell script "open -R " & quoted form of rutaDmg
		end if
	end if
	do shell script "open " & quoted form of rutaApp
end terminarBien

on traerAlFrente()
	-- pide a macOS que ponga el instalador delante; si lo deniega, el icono del Dock salta
	-- hasta que se pulsa (y entonces la ventana queda delante)
	try
		activate
	end try
end traerAlFrente

on trocear(texto, separador)
	set anteriores to AppleScript's text item delimiters
	set AppleScript's text item delimiters to separador
	set partes to text items of texto
	set AppleScript's text item delimiters to anteriores
	return partes
end trocear

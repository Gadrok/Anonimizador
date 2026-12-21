"""Categorías de datos personales (módulo ligero: lo usa la ventana al arrancar)."""

from collections import OrderedDict

# clave: (etiqueta en la interfaz, marcador de sustitución, activa por defecto)
CATEGORIAS = OrderedDict([
    ("nombre", ("Nombres y apellidos", "[NOMBRE]", True)),
    ("dni", ("DNI, NIE y pasaporte", "[DNI]", True)),
    ("telefono", ("Teléfonos", "[TELÉFONO]", True)),
    ("email", ("Correos electrónicos", "[EMAIL]", True)),
    ("direccion", ("Direcciones y códigos postales", "[DIRECCIÓN]", True)),
    ("banco", ("Cuentas bancarias y tarjetas", "[CUENTA]", True)),
    ("nss", ("Nº Seguridad Social", "[NSS]", True)),
    ("nacimiento", ("Fechas de nacimiento", "[FECHA NAC.]", True)),
    ("matricula", ("Matrículas de vehículos", "[MATRÍCULA]", True)),
    ("ip", ("Direcciones IP", "[IP]", True)),
    ("csv", ("CSV y códigos QR", "[CÓDIGO]", True)),
    ("nrp", ("Registro de personal", "[NRP]", True)),
    ("sensible", ("Datos sensibles", "[SENSIBLE]", False)),
    ("cara", ("Rostros", "[ROSTRO]", False)),
    ("firma", ("Firmas y sellos", "[FIRMA]", False)),
    ("fecha", ("Todas las fechas", "[FECHA]", False)),
    ("personalizado", ("Términos personalizados", "[OCULTO]", True)),
])

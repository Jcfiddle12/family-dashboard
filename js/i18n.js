/* Family Dashboard: English and Spanish.
   The screens are written in English. When Spanish is chosen, this file swaps every piece of
   interface text as it appears, including dates and times. Things people type (event names,
   notes, dinners, emails) are left exactly as they are. */
var I18N = (function () {
  var lang = "en", observer = null, busy = false;

  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  var MON_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  var MON3 = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var MON3_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  var DAYS_ES = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
  var DAY3 = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var DAY3_ES = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
  var COMPASS = { N: "N", NE: "NE", E: "E", SE: "SE", S: "S", SW: "SO", W: "O", NW: "NO" };

  var ES = {
    // dashboard: header and calendar
    "Add": "Agregar", "Today": "Hoy", "Tomorrow": "Mañana", "Yesterday": "Ayer", "Tonight": "Esta noche",
    "Month": "Mes", "Day": "Día", "Calendars": "Calendarios", "all": "todos", "All": "Todos",
    "Inbox": "Bandeja", "Show all": "Mostrar todos", "Done": "Listo", "Sample data": "Datos de ejemplo",
    "Previous": "Anterior", "Next": "Siguiente", "View": "Vista", "Customize cards": "Personalizar tarjetas",
    "Search events": "Buscar eventos", "Refresh calendars": "Actualizar calendarios", "Settings": "Ajustes",
    "Jump to a month or date": "Ir a un mes o una fecha", "Family calendar": "Calendario familiar",
    "Time and date": "Hora y fecha", "Weather, tap for the full forecast": "Clima, toca para ver el pronóstico completo",
    "Nearby flights": "Vuelos cercanos", "Dismiss": "Descartar", "Close": "Cerrar", "Cancel": "Cancelar", "Save": "Guardar",
    "Edit": "Editar", "Erase": "Borrar", "Remove": "Quitar", "Undo": "Deshacer", "Back": "Atrás",
    "All day": "Todo el día", "Schedule": "Horario", "Happening now": "En curso", "Before today": "Antes de hoy",
    "New": "Nuevo", "+ Add an event": "+ Agregar un evento", "Calendar offline": "Calendario sin conexión",
    "Weather offline": "Clima sin conexión", "Weather unavailable": "Clima no disponible", "Loading weather": "Cargando el clima",
    "Getting the latest...": "Buscando lo más reciente...", "Up to date": "Al día",
    "Tap a card to swap it or change its color": "Toca una tarjeta para cambiarla o cambiar su color",
    "Reconnecting to the dashboard...": "Reconectando con el panel...",
    // add / event sheet
    "What": "Qué", "Starts": "Empieza", "Ends": "Termina", "Where (optional)": "Dónde (opcional)", "For": "Para",
    "Everyone": "Todos", "Filters": "Filtros", "Soccer practice": "Práctica de fútbol", "When": "Cuándo", "Where": "Dónde",
    "Calendar": "Calendario", "From email": "Del correo", "Give the event a name.": "Ponle nombre al evento.", "Pick a day.": "Elige un día.",
    "Color on this screen (the dot keeps its calendar color)": "Color en esta pantalla (el punto conserva el color del calendario)",
    "Emoji": "Emoji", "Apply to every repeat of this event": "Aplicar a todas las repeticiones de este evento",
    "These only change how it looks here. The original calendar is not changed.": "Esto solo cambia cómo se ve aquí. El calendario original no cambia.",
    "Hide this entry": "Ocultar este evento", "Tap again to hide": "Toca otra vez para ocultar", "⏳ Count down to this": "⏳ Cuenta regresiva para esto",
    "Calendars": "Calendarios", "On more than one calendar, shown once.": "Está en más de un calendario; se muestra una vez.",
    "Make filters like Trips or School in Settings (the gear), then tag events here.": "Crea filtros como Viajes o Escuela en Ajustes (el engranaje) y luego etiqueta eventos aquí.",
    "Default": "Predeterminado", "Pick any color": "Elegir cualquier color", "None": "Ninguno", "Delete": "Eliminar", "Deleted": "Eliminado",
    "Could not delete": "No se pudo eliminar", "Entry hidden": "Evento oculto", "Color changed": "Color cambiado", "Emoji changed": "Emoji cambiado",
    "Shown again": "Visible otra vez", "Note saved": "Nota guardada", "Note cleared": "Nota borrada", "Dinner saved": "Cena guardada",
    "Dinner cleared": "Cena borrada", "Card color changed": "Color de tarjeta cambiado", "Cities saved": "Ciudades guardadas",
    "Countdown saved": "Cuenta regresiva guardada", "Rooms saved": "Cuartos guardados", "Scene set": "Escena aplicada", "Hue connected": "Hue conectado",
    "Pick a date for the countdown.": "Elige una fecha para la cuenta regresiva.", "An email needs a look. Tap Inbox.": "Un correo necesita revisión. Toca Bandeja.",
    "Saved. Hold a card and pick Countdown to show it.": "Guardado. Mantén presionada una tarjeta y elige Cuenta regresiva para verla.",
    "Saved": "Guardado", "Saved.": "Guardado.",
    // flights
    "Overhead now": "Volando cerca", "Altitude": "Altitud", "Speed": "Velocidad", "Heading": "Rumbo", "From you": "Desde aquí",
    "To destination": "Al destino", "Aircraft": "Avión", "Unknown": "Desconocido", "Level": "Nivelado", "Route not available for this flight.": "Ruta no disponible para este vuelo.",
    "The map needs an internet connection. Flight details are below.": "El mapa necesita internet. Los detalles del vuelo están abajo.",
    "Loading map...": "Cargando el mapa...", "Photo: airport-data.com": "Foto: airport-data.com",
    "Flights offline": "Vuelos sin conexión",
    // weather
    "Tap for the full forecast": "Toca para ver el pronóstico completo", "Wind": "Viento", "Humidity": "Humedad", "UV index": "Índice UV",
    "Sunrise": "Amanecer", "Sunset": "Atardecer", "Rain today": "Lluvia hoy", "No rain expected": "No se espera lluvia",
    "Clear": "Despejado", "Mostly clear": "Mayormente despejado", "Partly cloudy": "Parcialmente nublado", "Cloudy": "Nublado", "Fog": "Niebla",
    "Freezing fog": "Niebla helada", "Light drizzle": "Llovizna ligera", "Drizzle": "Llovizna", "Heavy drizzle": "Llovizna intensa",
    "Freezing drizzle": "Llovizna helada", "Light rain": "Lluvia ligera", "Rain": "Lluvia", "Heavy rain": "Lluvia intensa", "Freezing rain": "Lluvia helada",
    "Light snow": "Nieve ligera", "Snow": "Nieve", "Heavy snow": "Nieve intensa", "Snow grains": "Granos de nieve", "Showers": "Chubascos",
    "Heavy showers": "Chubascos fuertes", "Snow showers": "Chubascos de nieve", "Thunderstorms": "Tormentas eléctricas", "Storms, hail": "Tormentas y granizo",
    "low": "bajo", "moderate": "moderado", "high": "alto", "very high": "muy alto",
    // alerts
    "Moderate": "Moderada", "Severe": "Severa", "Extreme": "Extrema", "Minor": "Menor",
    // jump + search
    "Go to": "Ir a", "Or a specific day": "O un día específico", "Open that day": "Abrir ese día", "Previous year": "Año anterior", "Next year": "Año siguiente",
    "Coming up": "Próximos", "Earlier": "Anteriores", "Dentist, soccer, birthday...": "Dentista, fútbol, cumpleaños...",
    "Searches two months back and a year ahead.": "Busca dos meses atrás y un año adelante.", "Loading...": "Cargando...",
    "Search is unavailable right now.": "La búsqueda no está disponible en este momento.",
    // inbox
    "People & senders": "Personas y remitentes", "Hidden entries": "Eventos ocultos", "Who is it for?": "¿Para quién es?",
    "No tag, so it went to": "Sin etiqueta, así que se asignó a", "because they forwarded it. Tap who it is for:": "porque esa persona lo reenvió. Toca para quién es:",
    "No date found": "No se encontró fecha", "Nothing was added. Add it yourself, or dismiss it.": "No se agregó nada. Agrégalo tú o descártalo.",
    "Add it myself": "Agregarlo yo", "Tip: add [Sam], [Alex] or [Everyone] to the subject when forwarding and the email skips this list.": "Consejo: agrega [Sam], [Alex] o [Everyone] al asunto al reenviar y el correo no pasará por esta lista.",
    "People (tags)": "Personas (etiquetas)", "Add person": "Agregar persona", "Allow": "Permitir", "Color": "Color",
    "Removing someone keeps their past events. Names become [Name] tags for forwarded emails.": "Quitar a alguien conserva sus eventos pasados. Los nombres se usan como etiquetas [Nombre] en los correos reenviados.",
    "Other allowed senders": "Otros remitentes permitidos",
    "Addresses that can send events but aren't a person here, like a shared family inbox. Events from them go to Everyone unless tagged.": "Direcciones que pueden enviar eventos pero no son una persona aquí, como un correo familiar compartido. Sus eventos van a Todos a menos que tengan etiqueta.",
    "Add an email address": "Agregar un correo", "New person's name": "Nombre de la persona nueva", "New person name": "Nombre de la persona nueva",
    "Add an allowed sender": "Agregar un remitente permitido", "Nothing hidden": "Nada oculto",
    "Entries you hide from an event's details show up here, so you can bring them back.": "Los eventos que ocultes desde sus detalles aparecen aquí para que puedas recuperarlos.",
    "Show again": "Mostrar otra vez", "All caught up": "Todo al día",
    // widgets
    "Show in this spot": "Mostrar en este lugar", "Clock": "Reloj", "Weather": "Clima", "Flights": "Vuelos", "Up next": "Próximos eventos",
    "Countdown": "Cuenta regresiva", "Family note": "Nota familiar", "Meal plan": "Menú de cenas", "Lights": "Luces", "World clock": "Reloj mundial",
    "on screen, will swap": "en pantalla, se intercambia", "Card color": "Color de la tarjeta", "Strength": "Intensidad", "Soft": "Suave", "Bold": "Fuerte",
    "Only changes this card on this screen. Works with light, dark and night looks.": "Solo cambia esta tarjeta en esta pantalla. Funciona con los modos claro, oscuro y nocturno.",
    "Nothing in the next two weeks.": "Nada en las próximas dos semanas.", "Nothing to count down to yet.": "Todavía no hay cuenta regresiva.",
    "Set a countdown": "Crear una cuenta regresiva", "days until": "días para", "day until": "día para", "days since": "días desde", "day since": "día desde",
    "A date": "Una fecha", "Next in a filter": "Lo próximo de un filtro", "Date": "Fecha", "Icon": "Ícono", "Count down to the next event tagged": "Contar hasta el próximo evento con el filtro",
    "Save countdown": "Guardar cuenta regresiva", "Tip: tap any event and choose \"Count down to this\".": "Consejo: toca cualquier evento y elige \"Cuenta regresiva para esto\".",
    "Europe trip": "Viaje a Europa", "Tap Edit to leave a note for the family.": "Toca Editar para dejar una nota a la familia.", "Edit the note": "Editar la nota",
    "Dinner at 6. Don't forget the dog's pills.": "Cena a las 6. No olviden las pastillas del perro.",
    "Dinners this week": "Cenas de la semana", "Tap to plan": "Toca para planear", "What's for dinner": "Qué hay de cenar", "Recent": "Recientes", "Tacos": "Tacos",
    "Tap a night on the card to plan dinner. Tonight's dinner also shows on the calendar's day view.": "Toca una noche en la tarjeta para planear la cena. La cena de hoy también aparece en la vista de día.",
    "All off": "Apagar todo", "All on": "Encender todo", "Rooms": "Cuartos", "Bulbs": "Focos", "White": "Blanco", "Warm": "Cálida", "Cool": "Fría", "Unreachable": "Sin conexión",
    "Tap to turn on or off. Hold for brightness and color.": "Toca para encender o apagar. Mantén presionado para brillo y color.",
    "Changes every light in the room.": "Cambia todas las luces del cuarto.", "This bulb only dims.": "Este foco solo se atenúa.",
    "That light is unreachable. Check that it's switched on at the wall.": "Esa luz no responde. Revisa que esté encendida en el interruptor.", "Off": "Apagado", "On": "Encendido", "Rooms to show": "Cuartos a mostrar", "zone": "zona", "Save rooms": "Guardar cuartos",
    "Disconnect bridge": "Desconectar el puente", "Brightness": "Brillo", "Scenes": "Escenas", "No scenes for this room. Make them in the Hue app.": "Este cuarto no tiene escenas. Créalas en la app de Hue.",
    "Connect your Philips Hue Bridge to control your lights here.": "Conecta tu puente Philips Hue para controlar tus luces aquí.", "Connect Hue": "Conectar Hue",
    "Connect your Hue Bridge": "Conecta tu puente Hue", "1. Press the round button on top of the Hue Bridge.": "1. Presiona el botón redondo encima del puente Hue.",
    "2. Within 30 seconds, tap Connect.": "2. Antes de 30 segundos, toca Conectar.", "Bridge address (leave empty to find it automatically)": "Dirección del puente (déjala vacía para buscarla automáticamente)",
    "Connect": "Conectar", "Connecting...": "Conectando...", "Checking the Hue Bridge...": "Revisando el puente Hue...", "No rooms found on the bridge.": "No se encontraron cuartos en el puente.",
    "Replace its battery soon.": "Cambia su batería pronto.", "All lights are off": "Todas las luces están apagadas", "Lights unavailable": "Luces no disponibles", "Hold this card to pick cities.": "Mantén presionada esta tarjeta para elegir ciudades.", "Save cities": "Guardar ciudades",
    "Honolulu": "Honolulu", "Mexico City": "Ciudad de México", "São Paulo": "São Paulo", "London": "Londres", "New York": "Nueva York", "Paris": "París",
    "Berlin": "Berlín", "Rome": "Roma", "Athens": "Atenas", "Cairo": "El Cairo", "Dubai": "Dubái", "Singapore": "Singapur", "Shanghai": "Shanghái",
    "Tokyo": "Tokio", "Seoul": "Seúl", "Sydney": "Sídney", "Dublin": "Dublín", "Auckland": "Auckland", "India": "India",
    // settings + wizard
    "Sample, nothing is saved": "Ejemplo, no se guarda nada", "Back to dashboard": "Volver al panel", "Home": "Casa", "People": "Personas", "Widgets": "Widgets",
    "Email": "Correo", "Screen": "Pantalla", "Updates and backups": "Actualizaciones y respaldos", "Dashboard settings": "Ajustes del panel", "Dashboard setup": "Configuración del panel",
    "Where is home?": "¿Dónde está tu casa?", "Used for the weather and for finding planes overhead. Search a city or ZIP code.": "Se usa para el clima y para encontrar aviones cercanos. Busca una ciudad o código postal.",
    "City or ZIP code": "Ciudad o código postal", "Austin, TX or 78701": "Austin, TX o 78701", "Search": "Buscar", "Use this tablet's location instead": "Usar la ubicación de esta tableta",
    "Name shown on the screen": "Nombre que se muestra en pantalla", "Save changes": "Guardar cambios", "Unsaved changes": "Cambios sin guardar",
    "Saved. The dashboard picks this up right away.": "Guardado. El panel lo aplica de inmediato.", "Searching...": "Buscando...", "Tap your town.": "Toca tu ciudad.",
    "Type a city or ZIP code.": "Escribe una ciudad o código postal.", "Asking for location...": "Pidiendo la ubicación...",
    "Location was blocked. Search for your town instead.": "Se bloqueó la ubicación. Busca tu ciudad.", "Pick a location first.": "Primero elige una ubicación.",
    "Nothing found. Try the city name and state.": "No se encontró nada. Prueba con el nombre de la ciudad y el estado.",
    "Who's in the house?": "¿Quiénes viven en la casa?",
    "Each person gets a color. Their events show in that color, and emails they forward are filed for them. Everyone else's events show as Family.": "Cada persona tiene un color. Sus eventos se muestran en ese color y los correos que reenvíe se asignan a esa persona. Los demás eventos se muestran como Familia.",
    "Name": "Nombre", "Email addresses they forward from": "Correos desde los que reenvía", "+ Add a person": "+ Agregar una persona",
    "Two people have the same name.": "Dos personas tienen el mismo nombre.", "Two calendars have the same name.": "Dos calendarios tienen el mismo nombre.",
    "Place search isn't working right now.": "La búsqueda de lugares no funciona en este momento.", "Your calendars": "Tus calendarios",
    "Add as many as you like: yours, Sam's, work, shared ones. Each one needs its private iCal link.": "Agrega todos los que quieras: el tuyo, el de Sam, el del trabajo, los compartidos. Cada uno necesita su enlace iCal privado.",
    "is kept by the dashboard. Emailed and on-screen events go here. Nothing to set up.": "lo maneja el panel. Aquí van los eventos de correos y los que agregues en pantalla. No hay nada que configurar.",
    "Belongs to": "Pertenece a", "No one (shared)": "Nadie (compartido)", "iCal link": "Enlace iCal", "Quiet calendar": "Calendario discreto",
    "Shows lighter and only fills spare room, so it never pushes other events into the +N by the date. Good for holidays.": "Se ve más tenue y solo ocupa el espacio libre, así que nunca empuja otros eventos a los +N junto a la fecha. Ideal para días festivos.",
    "Test link": "Probar enlace", "Checking...": "Revisando...", "+ Add a calendar": "+ Agregar un calendario", "+ US Holidays": "+ Días festivos de EE. UU.",
    "Where do I find the iCal link?": "¿Dónde encuentro el enlace iCal?", "(on a computer)": "(en una computadora)",
    "Open calendar.google.com, click the gear, then Settings.": "Abre calendar.google.com, haz clic en el engranaje y luego en Configuración.",
    "On the left, click the calendar's name.": "A la izquierda, haz clic en el nombre del calendario.",
    "Scroll to \"Integrate calendar\" and copy": "Baja hasta \"Integrar calendario\" y copia la",
    "Secret address in iCal format": "Dirección secreta en formato iCal",
    "outlook.com, Settings, Calendar, Shared calendars.": "outlook.com, Configuración, Calendario, Calendarios compartidos.",
    "Under \"Publish a calendar\", pick the calendar and \"Can view all details\", then Publish.": "En \"Publicar un calendario\", elige el calendario y \"Puede ver todos los detalles\", luego Publicar.",
    "Copy the": "Copia el enlace", "link.": ".",
    "In the Calendar app, tap the info button next to the calendar.": "En la app Calendario, toca el botón de información junto al calendario.",
    "Turn on Public Calendar and copy the link (it starts with webcal://).": "Activa Calendario público y copia el enlace (empieza con webcal://).",
    "Tip: copy the link on your phone, send it to yourself, and paste it here on the tablet.": "Consejo: copia el enlace en tu teléfono, envíatelo y pégalo aquí en la tableta.",
    "Give each calendar a name, like \"Alex Work\" or \"Sam\".": "Ponle nombre a cada calendario, como \"Trabajo de Alex\" o \"Sam\".",
    "Calendar links start with https:// or webcal://": "Los enlaces de calendario empiezan con https:// o webcal://",
    "Your filters": "Tus filtros",
    "Make your own buttons for the top of the calendar, like Trips, School or Appointments. On the tablet, tap any event and pick its filters. Tap a filter button to see only those events. Your calendars move into the Calendars menu next to them.": "Crea tus propios botones para la parte de arriba del calendario, como Viajes, Escuela o Citas. En la tableta, toca cualquier evento y elige sus filtros. Toca un botón de filtro para ver solo esos eventos. Tus calendarios pasan al menú Calendarios junto a ellos.",
    "Icon (shown before the event's name)": "Ícono (se muestra antes del nombre del evento)", "Color (events in this filter take this color)": "Color (los eventos de este filtro toman este color)",
    "Keep event's color": "Conservar el color del evento", "+ Add a filter": "+ Agregar un filtro", "Quick add": "Agregar rápido",
    "No filters yet. That is fine; the calendar then just shows the Calendars menu.": "Todavía no hay filtros. No pasa nada; el calendario solo muestra el menú Calendarios.",
    "Two filters have the same name.": "Dos filtros tienen el mismo nombre.", "\"All\" is already a button. Pick another name.": "\"Todos\" ya es un botón. Elige otro nombre.",
    "What shows in the three spots on the left, top to bottom. You can also press and hold a card on the dashboard to swap it.": "Lo que aparece en los tres lugares de la izquierda, de arriba abajo. También puedes mantener presionada una tarjeta en el panel para cambiarla.",
    "World clock cities": "Ciudades del reloj mundial", "Each widget can only be in one spot.": "Cada widget solo puede estar en un lugar.",
    "Philips Hue": "Philips Hue", "Rooms to show on the Lights widget": "Cuartos que se muestran en el widget de Luces", "Disconnect": "Desconectar",
    "Control your Hue lights from the Lights widget. Works on your home Wi-Fi, no Hue account needed.": "Controla tus luces Hue desde el widget de Luces. Funciona con el Wi-Fi de tu casa; no necesitas cuenta de Hue.",
    "Press the round button on top of the Hue Bridge.": "Presiona el botón redondo encima del puente Hue.", "Within 30 seconds, tap Connect.": "Antes de 30 segundos, toca Conectar.",
    "No rooms found.": "No se encontraron cuartos.", "Checking the Hue Bridge": "Revisando el puente Hue",
    "Forward emails to the Family calendar": "Reenvía correos al calendario familiar",
    "Forward an invite, reservation or school email to the dashboard's own Gmail address, and the event shows up on its own. Optional; you can turn it on later.": "Reenvía una invitación, una reservación o un correo de la escuela a la dirección de Gmail del panel y el evento aparece solo. Es opcional; puedes activarlo después.",
    "Add events by forwarding emails": "Agregar eventos reenviando correos", "First, make a Gmail just for the dashboard": "Primero, crea un Gmail solo para el panel",
    "Create a new Gmail account, for example": "Crea una cuenta nueva de Gmail, por ejemplo",
    "In that account: myaccount.google.com, Security, turn on": "En esa cuenta: myaccount.google.com, Seguridad, activa la",
    "2-Step Verification": "Verificación en 2 pasos",
    ", name it \"Family Dashboard\", and copy the 16-letter password.": ", ponle de nombre \"Family Dashboard\" y copia la contraseña de 16 letras.",
    "Dashboard's Gmail address": "Gmail del panel", "App password": "Contraseña de aplicación", "Test connection": "Probar conexión", "Signing in...": "Iniciando sesión...",
    "Connected. The dashboard can read this inbox.": "Conectado. El panel puede leer este buzón.", "Who can send to it": "Quién puede enviarle correos",
    "Other allowed addresses (optional)": "Otras direcciones permitidas (opcional)",
    "Emails from anyone else are ignored and never show up on the dashboard. Put [Sam] or [Everyone] in the subject to file an event for someone else.": "Los correos de cualquier otra persona se ignoran y nunca aparecen en el panel. Pon [Sam] o [Everyone] en el asunto para asignar un evento a otra persona.",
    "Reply to unknown senders that their email wasn't added": "Responder a remitentes desconocidos que su correo no se agregó",
    "Smarter reading with Claude (optional)": "Lectura más inteligente con Claude (opcional)",
    "The built-in reader handles most emails. For messy ones, Claude can read them instead. Needs an API key from console.anthropic.com; each email costs a fraction of a cent.": "El lector integrado entiende la mayoría de los correos. Para los complicados, Claude puede leerlos. Necesita una clave de API de console.anthropic.com; cada correo cuesta una fracción de centavo.",
    "Use Claude to read emails": "Usar Claude para leer correos", "Anthropic API key": "Clave de API de Anthropic", "16 letters, spaces are fine": "16 letras, los espacios no importan",
    "Enter the dashboard's Gmail address, or turn forwarding off.": "Escribe el Gmail del panel o desactiva el reenvío.", "Enter the app password, or turn forwarding off.": "Escribe la contraseña de aplicación o desactiva el reenvío.",
    "Screen settings": "Ajustes de pantalla", "You can change these any time.": "Puedes cambiarlos cuando quieras.", "Show planes within": "Mostrar aviones a menos de",
    "Night mode: dark screen and dimming": "Modo nocturno: pantalla oscura y atenuada", "Black screen overnight": "Pantalla negra durante la noche",
    "During night mode, after a minute untouched, the screen goes fully black. Tap anywhere to wake it.": "En el modo nocturno, si nadie toca la pantalla por un minuto, se pone completamente negra. Toca en cualquier parte para despertarla.", "Starts at": "Empieza a las", "Ends at": "Termina a las",
    "Warn when one person has two events at the same time": "Avisar cuando una persona tiene dos eventos a la misma hora",
    "Both events get a small warning mark. Tap one to see what it overlaps with. All-day, quiet and Everyone events don't count.": "Los dos eventos llevan una pequeña marca de aviso. Toca uno para ver con cuál coincide. No cuentan los eventos de todo el día, los discretos ni los de Todos.",
    "Overlaps with another event": "Coincide con otro evento", "Overlapping events": "Eventos que coinciden", "Overlaps with": "Coincide con",
    "Show events that are on more than one calendar only once": "Mostrar una sola vez los eventos que están en más de un calendario",
    "For example, a dinner on both your calendar and Sam's shows once, with a dot for each calendar.": "Por ejemplo, una cena que está en tu calendario y en el de Sam se muestra una vez, con un punto por cada calendario.",
    "Weather alerts from the National Weather Service": "Alertas del Servicio Meteorológico Nacional",
    "Warnings and advisories for your area show as a bar above the calendar.": "Las alertas y avisos de tu zona aparecen como una barra arriba del calendario.",
    "When nobody touches the screen, go back to this month after": "Cuando nadie toca la pantalla, volver a este mes después de",
    "Never": "Nunca", "Language": "Idioma", "Language / Idioma": "Idioma / Language",
    "Installing it moves this tablet off the Dev build.": "Al instalarla, esta tableta deja la versión de pruebas.",
    "Live channel": "Canal estable", "Dev channel": "Canal de pruebas", "Dev build, Live channel": "Versión de pruebas, canal estable", "Not checked for updates yet": "Todavía no se han buscado actualizaciones",
    "You're on the newest version.": "Tienes la versión más reciente.", "Check again": "Revisar otra vez", "Install update": "Instalar actualización",
    "Tap again to install": "Toca otra vez para instalar", "Tap again to restore": "Toca otra vez para restaurar", "Installing...": "Instalando...",
   
    "Install updates overnight": "Instalar actualizaciones de noche",
    "Checks your update channel once a day. With this on, a new version installs by itself between 3 and 5 AM, after a backup. With it off, a dot shows on the gear and you tap Install update here.": "Revisa tu canal de actualizaciones una vez al día. Si está activado, la nueva versión se instala sola entre las 3 y las 5 AM, después de una copia de seguridad. Si está desactivado, aparece un punto en el engranaje y tocas Instalar actualización aquí.",
    "Custom update link (leave blank to use the channel)": "Enlace personalizado (déjalo vacío para usar el canal)",
    "No release has been published yet.": "Todavía no se ha publicado ninguna versión.",
    "Couldn't reach GitHub to check for updates.": "No se pudo conectar con GitHub para buscar actualizaciones.",
    "Update channel": "Canal de actualizaciones", "Live (stable, recommended)": "Estable (recomendado)", "Dev (newest features, may have bugs)": "Pruebas (lo más nuevo, puede tener fallos)",
    "Dev gets test builds first. Switch back to Live any time, save, then tap Check again to return to the stable version.": "Pruebas recibe las versiones nuevas primero. Vuelve a Estable cuando quieras, guarda y toca Revisar otra vez para regresar a la versión estable.",
    "Switch to Live": "Cambiar a Estable", "Needs a look": "Necesita atención", "+ Add your own filters": "+ Agrega tus propios filtros", "Flight data unavailable right now.": "Datos de vuelos no disponibles por ahora.", "Calendar offline": "Calendario sin conexión", "It took too long to answer.": "Tardó demasiado en responder.", "No internet, or the address is wrong.": "No hay internet, o la dirección está mal.",
    "Nothing answered at that address.": "Nada respondió en esa dirección.", "The email or app password was not accepted.": "No se aceptó el correo o la contraseña de aplicación.", "Couldn't connect.": "No se pudo conectar.", "Weather can't update": "El clima no se puede actualizar",
    "Usually the internet. The last forecast stays on screen for up to 12 hours.": "Casi siempre es el internet. El último pronóstico se queda en pantalla hasta 12 horas.",
    "Everything is working again.": "Todo funciona otra vez.", "The light goes away by itself once things work again.": "La luz se apaga sola cuando todo vuelve a funcionar.",
    "Email sign-in failed": "Falló el inicio de sesión del correo", "Email forwarding can't connect": "El reenvío de correo no se puede conectar",
    "Can't reach the Hue Bridge": "No se puede conectar con el Hue Bridge", "The Hue Bridge doesn't recognize this dashboard": "El Hue Bridge no reconoce este tablero",
    "Flight data unavailable": "Datos de vuelos no disponibles", "Can't check for updates": "No se pueden buscar actualizaciones",
    "Check that its link still works in Settings, Calendars. The last saved copy keeps showing meanwhile.": "Revisa que su enlace siga funcionando en Ajustes, Calendarios. Mientras tanto se sigue mostrando la última copia guardada.",
    "Check the dashboard's email address and app password in Settings, Email.": "Revisa el correo del tablero y la contraseña de aplicación en Ajustes, Correo.",
    "Usually the internet. It tries again every few minutes.": "Casi siempre es el internet. Lo vuelve a intentar cada pocos minutos.",
    "Check that the Hue Bridge is plugged in and on the same Wi-Fi. A fixed address for it in your router helps.": "Revisa que el Hue Bridge esté conectado y en la misma red Wi-Fi. Ayuda darle una dirección fija en tu router.",
    "Connect it again in Settings, Lights.": "Vuelve a conectarlo en Ajustes, Luces.",
    "Settings restored from a backup": "Se restauraron los ajustes de un respaldo", "Family calendar restored from a backup": "Se restauró el calendario familiar de un respaldo",
    "Colors and hidden events restored from a backup": "Se restauraron los colores y eventos ocultos de un respaldo", "Widgets restored from a backup": "Se restauraron los widgets de un respaldo",
    "Settings file was damaged": "El archivo de ajustes estaba dañado", "Family calendar file was damaged": "El archivo del calendario familiar estaba dañado",
    "Colors and hidden events file was damaged": "El archivo de colores y eventos ocultos estaba dañado", "Widgets file was damaged": "El archivo de widgets estaba dañado",
    "The file was damaged or replaced. Changes made after that backup may be missing. Older backups are in Settings, Updates and backups.": "El archivo estaba dañado o fue reemplazado. Pueden faltar cambios hechos después de ese respaldo. Hay respaldos anteriores en Ajustes, Actualizaciones y respaldos.",
    "There was no backup to use, so it starts empty. The damaged file is kept next to it on the device.": "No había un respaldo para usar, así que empieza vacío. El archivo dañado se guarda junto a él en el dispositivo.",
    "The new version didn't start properly. It won't install overnight again, but the next version will.": "La versión nueva no arrancó bien. No se volverá a instalar por la noche, pero la siguiente versión sí.",
    "The update didn't work in a test run, so it wasn't installed. Your current version is untouched.": "La actualización falló en una prueba, así que no se instaló. Tu versión actual sigue igual.",
    "This only works on the dashboard device itself.": "Esto solo funciona en el dispositivo del tablero.",
    "The dashboard isn't answering yet. Trying again...": "El tablero todavía no responde. Intentando de nuevo...",
    "The free flight feeds are down or busy. It tries again by itself.": "Las fuentes gratuitas de vuelos están caídas u ocupadas. Lo vuelve a intentar solo.",
    "Usually the internet. It tries again by itself.": "Casi siempre es el internet. Lo vuelve a intentar solo.", "Sensors": "Sensores", "Status": "Estado", "Motion now": "Movimiento ahora", "No motion yet": "Sin movimiento aún", "Not used yet": "Sin usar aún",
    "Not in a room": "Sin cuarto", "Temperature": "Temperatura", "Light": "Luz", "Battery": "Batería", "No battery": "Sin batería",
    "That sensor is unreachable. Check its battery.": "No se puede conectar con ese sensor. Revisa su batería.",
    "While it's off, the sensor's motion automations don't run.": "Mientras está apagado, las automatizaciones de movimiento del sensor no funcionan.",
    "Switches can't be turned off. Change what their buttons do in the Hue app.": "Los interruptores no se pueden apagar. Cambia lo que hacen sus botones en la app de Hue.",
    "Tap to turn on or off. Hold for brightness and color, or for a sensor's details.": "Toca para encender o apagar. Mantén presionado para brillo y color, o para ver los detalles de un sensor.", "Report a problem": "Reportar un problema", "What went wrong": "Qué salió mal", "Include technical details": "Incluir detalles técnicos",
    "Names, links and email addresses are taken out first.": "Primero se quitan los nombres, enlaces y correos electrónicos.",
    "Make report": "Crear reporte", "Say what went wrong first.": "Primero di qué salió mal.", "Couldn't make the report.": "No se pudo crear el reporte.",
    "Scan this with your phone. GitHub opens with the report filled in; check it and send it.": "Escanéalo con tu teléfono. GitHub se abre con el reporte ya escrito; revísalo y envíalo.",
    "A copy is saved on this tablet.": "Se guardó una copia en esta tableta.",
    "The weather card stayed blank after the tablet woke up.": "La tarjeta del clima se quedó en blanco al despertar la tableta.", "Got it!": "¡Entendido!", "Here's what's new.": "Esto es lo nuevo.",
    "If GitHub can't be reached, \"Install update\" uses the highest version Family Dashboard zip in this tablet's Downloads folder.": "Si no se puede llegar a GitHub, \"Instalar actualización\" usa el zip de Family Dashboard con la versión más alta en la carpeta Descargas de esta tableta.",
    "Log": "Registro", "Refresh": "Actualizar", "Nothing in the log yet.": "Todavía no hay nada en el registro.", "Couldn't get the log. Try again.": "No se pudo obtener el registro. Inténtalo de nuevo.",
    "What the dashboard has been doing since it last started, up to 200 lines, the newest at the bottom. Passwords and private links are left out.": "Lo que el panel ha hecho desde que arrancó, hasta 200 líneas en inglés, con la más reciente al final. No incluye contraseñas ni enlaces privados.",
    "Export and import": "Exportar e importar", "Export settings": "Exportar ajustes", "Import settings": "Importar ajustes", "Import": "Importar", "In Downloads": "En Descargas", "Choose a file": "Elegir un archivo",
    "Moves everything to another device, or keeps a copy somewhere else: settings, people, calendars, filters, widgets, card colors, the Family calendar and on-screen changes, in one file.": "Lleva todo a otro dispositivo o guarda una copia en otro lugar: ajustes, personas, calendarios, filtros, widgets, colores de las tarjetas, el calendario familiar y los cambios en pantalla, en un solo archivo.",
    "Keep the file private.": "No compartas este archivo.", "It holds your private calendar links and the email app password.": "Contiene tus enlaces privados de calendario y la contraseña de aplicación del correo.",
    "Exports in this device's Downloads folder show here by themselves. Importing replaces what is set up on this device, after a backup, and restarts the dashboard.": "Los archivos exportados que estén en Descargas aparecen aquí solos. Al importar se reemplaza lo configurado en este dispositivo, después de un respaldo, y el panel se reinicia.",
    "Moving from another device? Import its settings": "¿Vienes de otro dispositivo? Importa sus ajustes",
    "On the old device, open Settings, Updates and backups and tap Export settings. Then bring the file here.": "En el dispositivo anterior, abre Ajustes, Actualizaciones y respaldos y toca Exportar ajustes. Luego trae el archivo aquí.",
    "Tap again to replace everything": "Toca otra vez para reemplazar todo", "Checking the file...": "Revisando el archivo...", "The import failed.": "La importación falló.", "Importing the settings": "Importando los ajustes",
    "Exporting...": "Exportando...", "Downloading the file.": "Descargando el archivo.", "Nothing to export in sample mode.": "No hay nada que exportar en modo de ejemplo.", "Nothing can be imported in sample mode.": "No se puede importar en modo de ejemplo.",
    "That isn't a settings file from this dashboard.": "Ese no es un archivo de ajustes de este panel.", "That file isn't in Downloads any more.": "Ese archivo ya no está en Descargas.",
    "That file is from a newer version. Update this dashboard first, then import it.": "Ese archivo es de una versión más nueva. Actualiza este panel primero y luego impórtalo.",
    "That settings file is damaged, so nothing was changed.": "Ese archivo de ajustes está dañado, así que no se cambió nada.",
    "The dashboard couldn't start with those settings, so nothing was changed.": "El panel no pudo arrancar con esos ajustes, así que no se cambió nada.",
    "Backups": "Respaldos", "Your settings, Family calendar, widgets and on-screen changes are backed up every night. The last three weeks are kept.": "Tus ajustes, el calendario familiar, los widgets y los cambios en pantalla se respaldan cada noche. Se guardan las últimas tres semanas.",
    "Back up now": "Respaldar ahora", "Backing up...": "Respaldando...", "Backed up.": "Respaldado.", "Restore": "Restaurar", "Restart": "Reiniciar",
    "Restart the dashboard program. It also restarts on its own if it ever stops.": "Reinicia el programa del panel. También se reinicia solo si alguna vez se detiene.",
    "Restart now": "Reiniciar ahora", "No backups yet. The first one is made tonight.": "Todavía no hay respaldos. El primero se hace esta noche.",
    "Restarting the dashboard": "Reiniciando el panel", "Restoring the backup": "Restaurando el respaldo", "This takes a few seconds. The page reloads on its own.": "Tarda unos segundos. La página se recarga sola.",
    "Couldn't check for updates.": "No se pudo buscar actualizaciones.", "Nothing to install in sample mode.": "No hay nada que instalar en el modo de ejemplo.",
    "Let's set up your dashboard": "Vamos a configurar tu panel", "A few quick steps and the screen is ready. Each step can be changed later from the Settings button on the dashboard.": "Unos pasos rápidos y la pantalla queda lista. Cada paso se puede cambiar después desde el botón Ajustes del panel.",
    "Where you live, for weather and planes overhead": "Dónde vives, para el clima y los aviones cercanos", "Who's in the house, and their colors": "Quiénes viven en la casa y sus colores",
    "Your own filters, like Trips or School": "Tus propios filtros, como Viajes o Escuela", "Forwarding emails to the Family calendar (optional)": "Reenvío de correos al calendario familiar (opcional)",
    "Screen and night mode": "Pantalla y modo nocturno", "Takes about 10 minutes. Having your phone nearby helps for copying calendar links.": "Toma unos 10 minutos. Tener tu teléfono cerca ayuda para copiar los enlaces de los calendarios.",
    "Let's go": "Empecemos", "Ready to save": "Listo para guardar", "Check everything, then save. The dashboard opens right after.": "Revisa todo y guarda. El panel se abre enseguida.",
    "Save and open dashboard": "Guardar y abrir el panel", "Saving...": "Guardando...", "Email forwarding": "Reenvío de correos",
    "No one yet, everything shows as Family": "Nadie todavía; todo se muestra como Familia",
    "Trips": "Viajes", "Appointments": "Citas", "School": "Escuela", "Birthdays": "Cumpleaños", "Bills": "Facturas", "Date night": "Noche de pareja",
    "Family Dashboard": "Family Dashboard",
    // other devices, updates and imports (1.4.3)
    "On your phones": "En tus teléfonos",
    "On each phone, add a subscribed calendar with this link. It works on your home Wi-Fi.": "En cada teléfono, agrega un calendario suscrito con este enlace. Funciona en el Wi-Fi de tu casa.",
    "Keep the link private: anyone on your Wi-Fi who has it can read the Family calendar.": "No compartas el enlace: cualquiera en tu Wi-Fi que lo tenga puede leer el calendario familiar.",
    "Keep the old phone link working": "Mantener activo el enlace anterior",
    "The link from before version 1.4.3 has no key, so anyone on your Wi-Fi can read the Family calendar with it. Put the new link on each phone, then turn this off.": "El enlace de antes de la versión 1.4.3 no tiene clave, así que cualquiera en tu Wi-Fi puede leer el calendario familiar con él. Pon el enlace nuevo en cada teléfono y luego desactiva esto.",
    "Other devices on your Wi-Fi can open the dashboard": "Otros dispositivos de tu Wi-Fi pueden abrir el panel",
    "Anyone on your Wi-Fi can then see every calendar and the inbox, and add or delete events. Settings still only opens here.": "Cualquiera en tu Wi-Fi podrá ver todos los calendarios y la bandeja, y agregar o eliminar eventos. Los ajustes se siguen abriendo solo aquí.",
    "A zip in Downloads only installs when you tap that button, never overnight.": "Un zip en Descargas solo se instala cuando tocas ese botón, nunca de noche.",
    "This one comes from the Downloads folder. It is the same as the one on GitHub.": "Esta viene de la carpeta Descargas. Es igual a la de GitHub.",
    "This one comes from the Downloads folder and isn't the same as that version on GitHub, so it can't be installed. Delete the zip.": "Esta viene de la carpeta Descargas y no es igual a esa versión en GitHub, así que no se puede instalar. Borra el zip.",
    "This one comes from the Downloads folder and wasn't checked against GitHub. Only install it if you put it there yourself.": "Esta viene de la carpeta Descargas y no se comparó con GitHub. Instálala solo si tú la pusiste ahí.",
    "An update is already being installed.": "Ya se está instalando una actualización.",
    "The update's link isn't secure (https), so it wasn't installed.": "El enlace de la actualización no es seguro (https), así que no se instaló.",
    "The update came without a checksum, so it wasn't installed.": "La actualización llegó sin suma de verificación, así que no se instaló.",
    "The download didn't match its checksum, so it wasn't installed.": "La descarga no coincide con su suma de verificación, así que no se instaló.",
    "The zip in Downloads isn't the same as that version on GitHub, so it wasn't installed.": "El zip de Descargas no es igual a esa versión en GitHub, así que no se instaló.",
    "The update isn't the version it says it is, so it wasn't installed.": "La actualización no es la versión que dice ser, así que no se instaló.",
    "The update couldn't be copied, maybe because the storage is full. Your current version stays.": "No se pudo copiar la actualización, quizá porque el almacenamiento está lleno. Se queda tu versión actual.",
    "The update has an error in it, so it wasn't installed. Your current version is untouched.": "La actualización tiene un error, así que no se instaló. Tu versión actual sigue igual.",
    "That zip is too big to be an update, so it wasn't installed.": "Ese zip es demasiado grande para ser una actualización, así que no se instaló.",
    "The answer was too big, so it wasn't used.": "La respuesta era demasiado grande, así que no se usó.",
    "Bad request.": "La solicitud no es válida.", "The dashboard couldn't save that. Try again.": "El panel no pudo guardar eso. Inténtalo de nuevo.",
    // added in 1.4.3: the screen
    "Couldn't save that. Try again.": "No se pudo guardar. Inténtalo de nuevo.", "Couldn't delete that. Try again.": "No se pudo eliminar. Inténtalo de nuevo.",
    "Added, but its filters weren't saved. Tap the event to set them.": "Se agregó, pero sus filtros no se guardaron. Toca el evento para elegirlos.",
    "Couldn't get the latest. Try again.": "No se pudo obtener lo más reciente. Inténtalo de nuevo.",
    "Weather data by Open-Meteo.com": "Datos del clima de Open-Meteo.com", "Flight data: adsb.fi, adsb.lol, airplanes.live": "Datos de vuelos: adsb.fi, adsb.lol, airplanes.live",
    "Checking your lights...": "Revisando tus luces...",
    "Can't reach your Hue Bridge. Check that it's plugged in and on the same Wi-Fi.": "No se puede conectar con tu puente Hue. Revisa que esté enchufado y en la misma red Wi-Fi.",
    "The Hue Bridge no longer recognizes this dashboard. Connect it again.": "El puente Hue ya no reconoce este panel. Vuelve a conectarlo.",
    // older text that was still in English; tests/check_spanish.js found it
    "Tap again to delete": "Toca otra vez para eliminar", "Tap again to remove": "Toca otra vez para quitar", "Add an event": "Agregar un evento", "not connected": "sin conectar",
    "Calendars marked not connected need their iCal link in config.json. See README.txt.": "Los calendarios marcados como sin conectar necesitan su enlace iCal en config.json. Consulta README.txt.",
    "Add a calendar with \"source\": \"dashboard\" in config.json to use this.": "Para usar esto, agrega un calendario con \"source\": \"dashboard\" en config.json.",
    "Route unknown": "Ruta desconocida", "Looking for aircraft...": "Buscando aviones...", "Untitled": "Sin título", "Card": "Tarjeta",
    "Emails that need a decision show up here: ones without a [Name] tag, and ones where no date was found.": "Aquí aparecen los correos que necesitan una decisión: los que no tienen una etiqueta [Nombre] y los que no tienen una fecha.",
    "No tag and an unknown forwarder, so it went to": "Sin etiqueta y reenviado por alguien desconocido, así que se asignó a", ". Tap who it is for:": ". Toca para quién es:",
    "People and senders can only be changed on the dashboard screen itself.": "Las personas y los remitentes solo se pueden cambiar en la pantalla del panel.",
    "Email removed": "Correo quitado", "Sender removed": "Remitente quitado", "That email address doesn't look right.": "Esa dirección de correo no parece correcta.",
    "\"Everyone\" is already used for family events.": "\"Everyone\" ya se usa para los eventos de toda la familia.",
    "\"Everyone\" is used for family events. Pick another name.": "\"Everyone\" se usa para los eventos de toda la familia. Elige otro nombre.",
    "Color wheel. Drag to pick a color": "Rueda de colores. Arrastra para elegir un color", "Color code": "Código de color", "Use this color": "Usar este color",
    "Enter the email address and app password first.": "Primero escribe el correo y la contraseña de aplicación.", "Saved. Leave blank to keep it.": "Guardada. Déjala en blanco para conservarla.",
    "Change anything below, then save on the last step.": "Cambia lo que quieras abajo y guarda en el último paso.", "Add email addresses to people on the People step.": "Agrega correos a las personas en el paso Personas.",
    "It hasn't come back yet. Run start.sh in Termux, or restart the tablet.": "Todavía no ha vuelto. Ejecuta start.sh en Termux o reinicia la tableta.",
    "Could not save.": "No se pudo guardar.", "The update failed.": "La actualización falló.", "This browser can't share its location. Search instead.": "Este navegador no puede compartir su ubicación. Busca tu ciudad."
  };
  // time-of-day words that appear on their own
  ES["AM"] = "a. m."; ES["PM"] = "p. m.";
  DAY3.forEach(function (d, i) { ES[d] = cap(DAY3_ES[i]); });
  MON3.forEach(function (m, i) { ES[m] = cap(MON3_ES[i]); });
  DAYS.forEach(function (d, i) { ES[d] = cap(DAYS_ES[i]); });

  // calendars, emails and time zones
  Object.assign(ES, {
    "Show private events as Busy": "Mostrar los eventos privados como Ocupado",
    "Events marked private on a linked calendar show without their title, place or notes.": "Los eventos marcados como privados en un calendario enlazado se muestran sin título, lugar ni notas.",
    "Emails that need a decision show up here: ones without a [Name] tag, ones where no date was found, and ones that may not be from who they say.": "Aquí aparecen los correos que necesitan una decisión: los que no tienen una etiqueta [Nombre], los que no tienen fecha y los que quizá no sean de quien dicen ser.",
    "Sender not confirmed": "Remitente sin confirmar",
    "It claims to be from this address, but the mail service couldn't confirm that, so nothing was added. If you know it's real, add it yourself.": "Dice ser de esta dirección, pero el servicio de correo no pudo confirmarlo, así que no se agregó nada. Si sabes que es real, agrégalo tú.",
    "Anyone not listed here is ignored.": "Quien no esté en esta lista se ignora.",
    "At most once a day per sender, and 10 a day in total. Newsletters, no-reply addresses and senders the mail service can't confirm never get a reply.": "Como máximo una vez al día por remitente y 10 al día en total. Los boletines, las direcciones no-reply y los remitentes que el servicio de correo no puede confirmar nunca reciben respuesta.",
    "The mail server's security certificate couldn't be verified, so the password wasn't sent. Check the date and time on this device.": "No se pudo verificar el certificado de seguridad del servidor de correo, así que no se envió la contraseña. Revisa la fecha y la hora de este dispositivo.",
    "The mail server couldn't be verified": "No se pudo verificar el servidor de correo",
    "Often the date or time on this device is wrong, or the Wi-Fi has a sign-in page. No password is sent and no email is read until it's right.": "A menudo la fecha o la hora de este dispositivo está mal, o el Wi-Fi tiene una página de inicio de sesión. No se envía la contraseña ni se lee ningún correo hasta que esté bien.",
    "An email couldn't be saved": "No se pudo guardar un correo",
    "This device's storage may be full. The email stays unread and is tried again every few minutes.": "Puede que el almacenamiento de este dispositivo esté lleno. El correo queda sin leer y se vuelve a intentar cada pocos minutos.",
    "Couldn't save. This device's storage may be full.": "No se pudo guardar. Puede que el almacenamiento de este dispositivo esté lleno.",
    "This device's storage is full.": "El almacenamiento de este dispositivo está lleno.",
    "Time zone data is missing": "Faltan los datos de zonas horarias",
    "Events from other time zones can show at the wrong hour. Run the installer again on this device, then restart it.": "Los eventos de otras zonas horarias pueden mostrarse a otra hora. Vuelve a ejecutar el instalador en este dispositivo y luego reinícialo.",
    "The calendar service sent an empty answer.": "El servicio de calendario envió una respuesta vacía.",
    "The link opened a web page, not a calendar.": "El enlace abrió una página web, no un calendario.",
    "Only part of the calendar arrived.": "Solo llegó una parte del calendario.",
    "This calendar is too large.": "Este calendario es demasiado grande.",
    "Its security certificate couldn't be verified.": "No se pudo verificar su certificado de seguridad."
  });

  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  function word(t) { return ES.hasOwnProperty(t) ? ES[t] : t; }
  function lower(t) { return ES.hasOwnProperty(t) ? ES[t].charAt(0).toLowerCase() + ES[t].slice(1) : t; }
  var D = DAYS.join("|"), M = MONTHS.join("|"), D3 = DAY3.join("|"), M3 = MON3.join("|");
  function dl(d) { return DAYS_ES[DAYS.indexOf(d)]; }
  function ml(m) { return MON_ES[MONTHS.indexOf(m)]; }
  function d3(d) { return DAY3_ES[DAY3.indexOf(d)]; }
  function m3(m) { return MON3_ES[MON3.indexOf(m)]; }

  // pieces that can sit inside longer text: dates, times, directions
  var TOKENS = [
    [new RegExp("\\b(" + D + "), (" + M + ") (\\d{1,2})(?:, (\\d{4}))?\\b", "g"), function (_, d, m, n, y) { return dl(d) + ", " + n + " de " + ml(m) + (y ? " de " + y : ""); }],
    [new RegExp("\\b(" + D + ") (" + M + ") (\\d{1,2})\\b", "g"), function (_, d, m, n) { return dl(d) + " " + n + " de " + ml(m); }],
    [new RegExp("\\b(" + D + "), (" + M3 + ") (\\d{1,2})\\b", "g"), function (_, d, m, n) { return dl(d) + ", " + n + " " + m3(m); }],
    [new RegExp("\\b(" + D3 + "), (" + M3 + ") (\\d{1,2})(?:, (\\d{4}))?(?:, )?", "g"), function (_, d, m, n, y) { return d3(d) + ", " + n + " " + m3(m) + (y ? " " + y : "") + (_.slice(-2) === ", " ? ", " : ""); }],
    [new RegExp("\\b(" + M + ") (\\d{1,2})(?:, (\\d{4}))?\\b", "g"), function (_, m, n, y) { return n + " de " + ml(m) + (y ? " de " + y : ""); }],
    [new RegExp("\\b(" + M + ") (\\d{4})\\b", "g"), function (_, m, y) { return ml(m) + " de " + y; }],
    [new RegExp("\\b(" + M3 + ") (\\d{4})\\b", "g"), function (_, m, y) { return m3(m) + " " + y; }],
    [new RegExp("\\b(" + M3 + ") (\\d{1,2})\\b", "g"), function (_, m, n) { return n + " " + m3(m); }],
    [new RegExp("\\b(" + D3 + ") (\\d{1,2})/(\\d{1,2})\\b", "g"), function (_, d, a, b) { return d3(d) + " " + b + "/" + a; }],
    [new RegExp("\\b(" + D + ")\\b", "g"), function (_, d) { return dl(d); }],
    [/\btoday at\b/g, "hoy a las"], [/\byesterday at\b/g, "ayer a las"], [/ at (\d{1,2}:\d{2})/g, ", $1"],
    [/\b(\d{1,2})(:\d{2})? ?AM\b/g, "$1$2 a. m."], [/\b(\d{1,2})(:\d{2})? ?PM\b/g, "$1$2 p. m."],
    [/\bmi (N|NE|E|SE|S|SW|W|NW)\b/g, function (_, c) { return "mi " + COMPASS[c]; }],
    [/ · squawk /g, " · código "], [/\bknots\b/g, "nudos"], [/\bmiles\b/g, "millas"],
    [/ to (?=\d)/g, " a "], [new RegExp(" to (?=(" + DAYS_ES.join("|") + "),)", "g"), " al "], [/ \(all day\)$/, " (todo el día)"], [/, every repeat$/, ", todas las repeticiones"],
    [/(\d) hr\b/g, "$1 h"]
  ];
  // whole messages with names or numbers in them
  var RULES = [
    [/^(Today|Tomorrow|Yesterday), ([+-]?[\d.]+) hr$/, function (_, d, h) { return word(d) + ", " + h + " h"; }],
    [/^(Today|Tomorrow|Yesterday), same time$/, function (_, d) { return word(d) + ", misma hora"; }],
    [/^(Today|Tomorrow), (.+)$/, function (_, a, b) { return word(a) + ", " + b; }],
    [/^High (-?\d+)°, low (-?\d+)°$/, "Máx. $1°, mín. $2°"],
    [/^Feels (-?\d+)°, wind (N|NE|E|SE|S|SW|W|NW) (\d+) mph$/, function (_, f, c, s) { return "Sensación " + f + "°, viento " + COMPASS[c] + " " + s + " mph"; }],
    [/^Feels like (-?\d+)°$/, "Sensación térmica de $1°"],
    [/^(N|NE|E|SE|S|SW|W|NW) (\d+) mph$/, function (_, c, s) { return COMPASS[c] + " " + s + " mph"; }],
    [/^(N|NE|E|SE|S|SW|W|NW) \((\d+)°\)$/, function (_, c, d) { return COMPASS[c] + " (" + d + "°)"; }],
    [/^Gusts (\d+) mph$/, "Ráfagas de $1 mph"],
    [/^(\d+) \((low|moderate|high|very high)\)$/, function (_, n, l) { return n + " (" + ES[l] + ")"; }],
    [/^(.+), wind (\d+) mph$/, function (_, w, s) { return word(w) + ", viento " + s + " mph"; }],
    [/^([\d.]+) in expected$/, "Se esperan $1 in"],
    [/^Weather in (.+)$/, "Clima en $1"],
    [/^(\d+) within (\d+) mi$/, "$1 a menos de $2 mi"],
    [new RegExp("^until (" + D3 + ") (.+)$"), function (_, d, t) { return "hasta el " + d3(d) + " " + t; }], [/^until (.+)$/, "hasta $1"], [/^to (.+)$/, "hasta $1"], [/^Through (.+)$/, "Hasta $1"],
    [/^Updated to version (.+)$/, "Actualizado a la versión $1"], [/^Updated (.+)$/, "Actualizado $1"],
    [/^\+ Add to (.+)$/, function (_, d) { return "+ Agregar al " + lower(d); }],
    [/^Add to (.+)$/, "Agregar a $1"],
    [/^\+(\d+) more$/, "+$1 más"],
    [/^Climbing ([\d,]+) ft\/min$/, "Subiendo $1 ft/min"], [/^Descending ([\d,]+) ft\/min$/, "Descendiendo $1 ft/min"],
    [/^About (.+) at its current speed$/, "Unos $1 a su velocidad actual"],
    [/^(Moderate|Severe|Extreme|Minor|Unknown)( · .+)?$/, function (_, s, r) { return word(s) + (r || "").replace(" · until ", " · hasta "); }],
    [/^The calendar service said no \(error (\d+)\)\.( Copy the secret iCal address again; it may have been reset\.)?$/, function (_, n, hint) { return "El servicio de calendario dijo que no (error " + n + ")." + (hint ? " Copia otra vez la dirección iCal secreta; puede que haya cambiado." : ""); }],
    [/^Nothing matches "(.+)"\.$/, "Nada coincide con \"$1\"."],
    [/^Nothing planned for (.+)\.$/, function (_, d) { return "Nada planeado para el " + lower(d) + "."; }],
    [/^Needs a look \((\d+)\)$/, "Por revisar ($1)"], [/^Needs a look$/, "Por revisar"],
    [/^Keep as (.+)$/, "Dejar para $1"], [/^Add an email for (.+)$/, "Agregar un correo para $1"],
    [/^Remove (.+)$/, "Quitar $1"], [/^Color (#[0-9a-fA-F]{6})$/, "Color $1"],
    [/^Now showing (.+)$/, function (_, w) { return "Ahora se muestra: " + word(w); }],
    [/^(.+) and (.+) traded places$/, function (_, a, b) { return word(a) + " y " + word(b) + " cambiaron de lugar"; }],
    [/^Added (.+)$/, "Se agregó $1"], [/^Filed for (.+)$/, "Asignado a $1"], [/^New from email: (.+)$/, "Nuevo por correo: $1"],
    [/^Counting down to (.+)$/, "Cuenta regresiva para $1"],
    [/^Looking for the next (.+)\.\.\.$/, function (_, f) { return "Buscando lo próximo de " + word(f) + "..."; }],
    [/^No upcoming (.+) in the next year\.$/, function (_, f) { return "No hay " + word(f) + " en el próximo año."; }],
    [/^Dinner, (.+)$/, "Cena, $1"], [/^(\S+) Dinner:$/, "$1 Cena:"], [/^Dinner:$/, "Cena:"],
    [/^(\d+) of (\d+) on$/, "$1 de $2 encendidas"], [/^On, (\d+)%$/, "Encendido, $1%"], [/^Some on, (\d+)%$/, "Algunas encendidas, $1%"],
    [/^(.+) on or off$/, "$1: encender o apagar"], [/^(.+) brightness$/, "Brillo de $1"], [/^(.+) \(zone\)$/, "$1 (zona)"],
    [/^City (\d)$/, "Ciudad $1"], [/^Spot (\d)$/, "Lugar $1"], [/^Step (\d) of (\d)$/, "Paso $1 de $2"],
    [/^Version (.+) didn't start, so version (.+) was put back$/, "La versión $1 no arrancó, así que se volvió a la versión $2"], [/^Backup from (.+)$/, "Respaldo del $1"],
    [/^Version (.+) is ready$/, "La versión $1 está lista"],
    [/^(.+) battery is low \((\d+)%\)$/, "Batería baja: $1 ($2%)"],
    [/^Installed (.+)$/, "Instalada el $1"],
    [/^Checked (.+?), (?:(you're up to date)|(couldn't reach GitHub)|(no release has been published yet)|(Live )?([\d.]+) is ready( in Downloads)?)$/, function (_, when, ok, off, none, live, v, dl) {
      return "Última revisión: " + when + ", " + (ok ? "estás al día" : off ? "no se pudo conectar con GitHub" : none ? "todavía no se ha publicado ninguna versión" : "la versión " + (live ? "estable " : "") + v + " está lista" + (dl ? " en Descargas" : ""));
    }],
    [/^What's new in (.+)$/, "Novedades en $1"], [/^Calendar "(.+)" can't refresh$/, 'El calendario "$1" no se puede actualizar'], [/^Calendar "(.+)" can't load$/, 'El calendario "$1" no se puede cargar'],
    [/^Since (.+)$/, "Desde $1"], [/^Bright \((\d+) lux\)$/, "Claro ($1 lux)"], [/^Dark \((\d+) lux\)$/, "Oscuro ($1 lux)"], [/^The link wasn't found \((\d+)\)\.$/, "No se encontró el enlace ($1)."], [/^Access was refused \((\d+)\)\.$/, "Se negó el acceso ($1)."], [/^The service is having trouble \((\d+)\)\.$/, "El servicio tiene problemas ($1)."], [/^1 thing needs a look$/, "1 cosa necesita atención"], [/^(\d+) things need a look$/, "$1 cosas necesitan atención"], [/^Motion (\d+) min ago$/, "Movimiento hace $1 min"], [/^Motion (\d+) h ago$/, "Movimiento hace $1 h"], [/^Motion (\d+) d ago$/, "Movimiento hace $1 d"], [/^Motion just now$/, "Movimiento hace un momento"],
    [/^Used (\d+) min ago$/, "Usado hace $1 min"], [/^Used (\d+) h ago$/, "Usado hace $1 h"], [/^Used (\d+) d ago$/, "Usado hace $1 d"], [/^Used just now$/, "Usado hace un momento"],
    [/^Battery (\d+)%$/, "Batería $1%"], [/^(.+) is on$/, "$1 está encendido"], [/^(.+) is off\. Its motion automations won't run until it's back on\.$/, "$1 está apagado. Sus automatizaciones de movimiento no funcionarán hasta que lo enciendas."], [/^This is Dev build (.+)\. Say what happened and what you expected instead\.$/, "Esta es la versión de pruebas $1. Di qué pasó y qué esperabas."], [/^Report #(\d+) is ready$/, "El reporte #$1 está listo"], [/^Live version (.+) is ready\. Installing it moves this tablet off the Dev build\.$/, "La versión estable $1 está lista. Al instalarla, esta tableta deja la versión de pruebas."],
    [/^Version (.+)$/, "Versión $1"], [/^Installing version (.+)$/, "Instalando la versión $1"],
    [/^(.+) \(before a restore\)$/, "$1 (antes de restaurar)"], [/^(.+) \(before an import\)$/, "$1 (antes de importar)"], [/^(.+) \(before an update\)$/, "$1 (antes de actualizar)"], [/^(.+) \(manual\)$/, "$1 (manual)"],
    [/^Saved in Downloads: (.+)$/, "Guardado en Descargas: $1"],
    [/^Home: (.+)$/, "Casa: $1"], [/^(.+)\. Time zone (.+)$/, "$1. Zona horaria $2"],
    [/^Connected to the bridge at (.+)\.(.*)$/, "Conectado al puente en $1.$2"],
    [/^(\d+) miles$/, "$1 millas"], [/^(\d+) minutes?$/, function (_, n) { return n + (n === "1" ? " minuto" : " minutos"); }],
    [/^Works\. (\d+) events? in the next 30 days(?: in "(.+)")?\.$/, function (_, n, c) { return "Funciona. " + n + (n === "1" ? " evento" : " eventos") + " en los próximos 30 días" + (c ? " en \"" + c + "\"" : "") + "."; }],
    [/^Could not test it: (.+)$/, "No se pudo probar: $1"],
    [/^Planes within (\d+) miles\. Duplicates (combined|shown separately)\. Night mode (.+)\.$/, function (_, r, d, n) { return "Aviones a menos de " + r + " millas. Duplicados " + (d === "combined" ? "combinados" : "por separado") + ". Modo nocturno " + (n === "off" ? "desactivado" : n.replace(" to ", " a ")) + "."; }],
    [/^On, using (.+)$/, "Activado, con $1"],
    [/^Offline, showing calendars saved at (.+)$/, "Sin conexión, mostrando calendarios guardados a las $1"],
    [/^Weather offline, showing the (.+) forecast$/, "Clima sin conexión, mostrando el pronóstico de las $1"],
    [/^Couldn't load (.+)$/, "No se pudo cargar $1"],
    [/^Shows in (.+)'s color\.$/, "Se muestra con el color de $1."],
    [/^Weather alerts unavailable(.*)$/, "Alertas del clima no disponibles$1"],
    [/^The update is missing (.+), so it wasn't installed\.$/, "A la actualización le falta $1, así que no se instaló."],
    [/^The calendar "(.*)" in that file has a link that can't be used, so nothing was changed\.$/, 'El calendario "$1" de ese archivo tiene un enlace que no se puede usar, así que no se cambió nada.'],
    // added in 1.4.3
    [/^Quiet skies\. Nothing within ([\d.]+) miles right now\.$/, "Cielo tranquilo. Nada a menos de $1 millas ahora."], [/^Operated by (.+)$/, "Operado por $1"], [/^Removed (.+)$/, "Se quitó a $1"],
    [/^(.+) is already on the list\.$/, "$1 ya está en la lista."], [/^(.+) is already here\.$/, "$1 ya está aquí."], [/^Couldn't connect: (.+)$/, "No se pudo conectar: $1"],
    [/^No email addresses\. Their events can still be tagged with \[(.+)\]\.$/, "Sin correos. Sus eventos todavía se pueden etiquetar con [$1]."],
    [/^From (.+), (?:(just now)|(\d+) (min|hr|day)s? ago)$/, function (_, from, now, n, unit) { return "De " + from + ", hace " + (now ? "un momento" : n + " " + (unit === "min" ? "min" : unit === "hr" ? "h" : n === "1" ? "día" : "días")); }],
    [/^This email address looks wrong: (.+)$/, "Esta dirección de correo parece incorrecta: $1"], [/^The link for "(.+)" should start with https:\/\/ or webcal:\/\/$/, "El enlace de \"$1\" debe empezar con https:// o webcal://"],
    [/^(.+) You can use the tablet location button instead\.$/, function (_, why) { return word(why) + " Puedes usar el botón de ubicación de la tableta."; }],
    [/^Dinner at (.+)$/, null]
  ];

  function tr(text) {
    if (lang !== "es" || !text) return text;
    var key = text.trim();
    if (!key || !/[A-Za-z]/.test(key)) return text;
    var lead = text.slice(0, text.indexOf(key)), tail = text.slice(text.indexOf(key) + key.length);
    var out = ES.hasOwnProperty(key) ? ES[key] : null;
    if (out === null) {
      for (var i = 0; i < RULES.length; i++) {
        if (RULES[i][0].test(key)) { if (RULES[i][1] === null) return text; out = key.replace(RULES[i][0], RULES[i][1]); break; }
      }
      var base = out === null ? key : out;
      var t2 = base;
      TOKENS.forEach(function (r) { t2 = t2.replace(r[0], r[1]); });
      if (t2 !== base) out = t2;
      if (out !== null && out !== key && /^[a-zá-ú]/.test(out) && /^[A-Z]/.test(key)) out = cap(out);
    }
    return out === null ? text : lead + out + tail;
  }

  // places that hold things people typed or other services wrote: never translated
  var SKIP = ".mev,.mbar,.dv-title,.note-text:not(.empty),.ml-row .m:not(.none),.un-row b,.srch-row b,#evTitle,.desc,.al-body,.cw-hex,.it .body,.it h3 .subj,.dv-meal b,[data-notr],textarea,code";
  function skip(el) { return !el || (el.closest && el.closest(SKIP)); }
  var ATTRS = ["placeholder", "aria-label", "title"];

  function translateNode(root) {
    if (lang !== "es" || !root) return;
    if (root.nodeType === 3) {
      if (!skip(root.parentNode)) { var v = tr(root.nodeValue); if (v !== root.nodeValue) root.nodeValue = v; }
      return;
    }
    if (root.nodeType !== 1 || root.nodeName === "SCRIPT" || root.nodeName === "STYLE") return;
    if (skip(root) && root.matches && root.matches(SKIP)) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n;
    var list = [];
    while ((n = w.nextNode())) list.push(n);
    list.forEach(function (t) {
      var p = t.parentNode;
      if (!p || p.nodeName === "SCRIPT" || p.nodeName === "STYLE" || skip(p)) return;
      var v = tr(t.nodeValue); if (v !== t.nodeValue) t.nodeValue = v;
    });
    var els = [root].concat([].slice.call(root.querySelectorAll ? root.querySelectorAll("[placeholder],[aria-label],[title],option") : []));
    els.forEach(function (e) {
      ATTRS.forEach(function (a) { var v = e.getAttribute && e.getAttribute(a); if (v) { var t = tr(v); if (t !== v) e.setAttribute(a, t); } });
    });
  }

  function apply(newLang) {
    lang = newLang === "es" ? "es" : "en";
    document.documentElement.lang = lang;
    if (lang === "es") {
      var t = tr(document.title); if (t !== document.title) document.title = t;
      busy = true; translateNode(document.body); busy = false;
      if (!observer && window.MutationObserver) {
        observer = new MutationObserver(function (muts) {
          if (busy) return;
          busy = true;
          muts.forEach(function (m) {
            if (m.type === "characterData") translateNode(m.target);
            else if (m.type === "attributes") translateNode(m.target);
            else m.addedNodes.forEach(function (n) { translateNode(n); });
          });
          busy = false;
        });
        observer.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
      }
    } else if (observer) {
      observer.disconnect(); observer = null;
    }
  }

  return { apply: apply, tr: tr, lang: function () { return lang; } };
})();

"""/help: la lista de comandos del bot, armada con los comandos que de verdad cargaron y filtrada por quién la pide.

- SECCIONES es la ficha de cada comando: (comando, quién puede usarlo, explicación).
- Una ficha se muestra solo si su comando está cargado en el bot (si un módulo no arrancó, no se ofrece).
- «Quién puede usarlo» se traduce a reglas de permisos.py: cada persona ve lo que puede usar.
  Dueño y administradores ven todo.
- Los comandos cargados que todavía no tienen ficha aparecen al final con su descripción de Discord,
  así ningún comando queda fuera de la ayuda.

Para documentar un comando nuevo, agregá su ficha acá; tests/test_ayuda.py falla si una ficha nombra
un comando que no existe o un «quién» que no se entiende.
"""
import re
import unicodedata

import discord

import permisos

from cta import CTA_LEGACY_MINUTES      # lo usa el texto de /compo legacy

# (sección, [(comando, quién puede usarlo, explicación breve)])
SECCIONES = [
    ("🛡️ CTA y composiciones", [
        ("/compo ver-builds nombre [build]", "Miembros", "Muestra las builds de una composición importada de AlbionZvZ: la lista con las posiciones donde se usa cada una y un menú para elegir una y ver su imagen (equipo, comida, poción y habilidades). Con `build` va directo a la imagen. Usa lo ya guardado: no consulta el sitio."),
        ("/compo ver-armaduras nombre", "Miembros", "Cuántas armaduras de placas (pecho) hay en cada party de una composición importada de AlbionZvZ, por ejemplo P1: Royal Armor 3, Judicator Armor 3. Cuenta la build principal de cada posición."),
        ("/cta nombre [tiempo] [titulo] [programar]", "Staff, Caller, Council", "Publica una CTA en el canal de CTA. Cada posición pide uno de los 11 roles de juego. Dura 40 min por defecto (mínimo 10). El título por defecto es la fecha y hora UTC redondeada del cierre (ej: CTA 31/10 22 UTC). `programar` (HH:MM UTC) la publica más tarde con @everyone y @here. Al cerrar la inscripción se arma el hilo del split y se crea el panel del combatlog con su tarea; al cerrar la CTA se crea la tarea del split. El rol Bomb se anota escribiendo `bomb` en el hilo de la CTA (y se desanota con `- bomb`); van al split y cuentan como anotados, en una lista aparte del panel. El rol Combat Looter se anota con `cl` (y se desanota con `- cl`) y entra al split como looter. Staff, Caller y Council pueden anotar o sacar a otros con «@persona bomb», «@persona cl», «@persona - bomb» o «@persona - cl». Al cerrar o cancelar la CTA se borra su hilo."),
        ("/content nombre [tiempo]", "Content Creator, Council", "Publica una CTA de content en el canal donde se usa el comando: igual que /cta pero sin Bomb ni tareas de combatlog, y su split es split-ava. Solo acepta composiciones creadas con `/compo crear content:True`. Quien la lanza puede terminarla o cancelarla con los botones. En el hilo, el Content Creator anota o saca gente con «@persona 21» / «@persona -21»."),
        ("/cta-admin combatlog titulo", "Staff, Council", "Crea un panel de combatlog suelto (sin CTA) en el canal de combatlog, con su hilo y la copia privada: los botones Subir combatlog, Subir chestlog y Auditar funcionan igual que en el de una CTA."),
        ("/compo ava nombre activar", "Council / Admin", "Marca si el split que sale de esa composición es un split-ava."),
        ("/compo content nombre activar", "Council / Admin", "true/false: marca si la composición se puede publicar con /content."),
        ("/config", "Administrador", "Panel para cambiar, sin tocar código, los canales del bot (logs, CTA, content, tareas, splits…) y qué roles pueden usar cada comando de economía/casino. Los cambios valen al instante y quedan avisados en el canal de logs."),
        ("/cta-admin activas", "Todos", "Muestra las CTA abiertas y cuándo cierran."),
        ("/cta-admin programadas", "Staff, Caller, Council", "Lista las CTA programadas que todavía no se publicaron (cuándo salen, composición y quién las programó)."),
        ("/cta-admin cancelar-programada programada", "Staff, Caller, Council", "Cancela una CTA programada antes de que se publique (elegila de la lista). Queda registrado en el canal de logs."),
        ("/cta-admin cerrar cta_id", "Staff, Caller, Council", "Cierra una CTA antes de tiempo."),
        ("/cta-admin asignar · /cta-admin liberar", "Staff, Caller, Council", "Pone o saca a un jugador de una posición."),
        ("/cta-admin historial", "Todos", "Últimas CTA cerradas."),
        ("/compo crear · listar · ver · editar", "Council / Admin", "Crear y administrar composiciones (`/compo crear content:True` la marca para /content; por defecto false): parties, posiciones y roles necesarios para anotarse. En el editor, «Editar party completa» te muestra la lista de la party para reescribirla de una."),
        ("/compo duplicar · renombrar · eliminar", "Council / Admin", "Copiar, renombrar o borrar una composición."),
        ("/compo legacy nombre activar", "Council / Admin", f"true/false: si está activada, en cada /cta con esa composición la Party 1 es solo para el rol Legacy los primeros {CTA_LEGACY_MINUTES} minutos."),
        ("/compo importar nombre link [content] · actualizar nombre", "Council / Admin", "Importa una compo de albionzvz.com (cada posición toma el rol de Discord según el arma) y la vuelve a leer del sitio cuando la modificás, mostrando los cambios antes de aplicar."),
        ("/compo builds nombre link", "Council / Admin", "Pone (o quita) el link de builds que aparece como «Builds» en el panel de la CTA."),
        ("/compo reglas listar|agregar|quitar|discord|restablecer", "Council / Admin", "Qué rol de combate (tank, healer, dps...) es cada arma. Viene con una lista por defecto y se puede editar."),
    ]),
    ("✍️ Dentro del hilo de una CTA", [
        ("`!lock @Rol` · `!unlock [@Rol]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: bloquea un rol de permiso (ej. `!lock @Healer`, también por nombre y varios separados por coma). Quien tenga ese rol solo puede anotarse en posiciones de ese rol, aunque tenga otros. Dura hasta `!unlock @Rol` (o `!unlock` para todos). El Staff igual puede anotarlo a mano. `!lock` solo muestra los bloqueos."),
        ("`!libre @Rol` · `!nolibre [@Rol]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: libera un rol de permiso (ej. `!libre @Tank`, también por nombre y varios separados por coma). Cualquiera puede anotarse en posiciones de ese rol aunque no lo tenga. El `!lock` tiene prioridad. Dura hasta `!nolibre @Rol` (o `!nolibre` para todos). `!libre` solo muestra los roles libres."),
        ("`!voice`", "Staff, Caller, Council", "Dentro del hilo de la CTA: quién está en el canal de voz de la CTA sin estar anotado y quién está anotado (posición, Bomb o CL) sin estar en voz."),
        ("`!liberar1y2`", "Staff, Caller, Council", "Dentro del hilo de la CTA: en cada /cta la Party 1 y 2 son solo para el rol Core; esto las abre para todos en esa CTA. Se sigue respetando el rol que pide cada posición (tank, healer, dps…)."),
        ("`!agregartiempo [minutos]`", "Staff, Caller, Council", "Dentro del hilo de la CTA: suma tiempo a la inscripción abierta (10 min si no ponés cuántos; ej: `!agregartiempo 15` o `1h`). Máx. 2 horas por vez."),
        ("`21`", "Todos", "Te anota en la posición 21 (si escribís otro número libre, te cambia)."),
        ("`-21` · `salir`", "Todos", "Te saca de la posición 21 / de donde estés."),
        ("`@persona 21` · `@persona -21`", "Staff", "Anota o saca a otra persona de una posición."),
    ]),
    ("📊 Estadísticas de la guild", [
        ("/stats casino [usuario]", "Miembros", "Tarjeta de stats de casino de una persona (por defecto, la tuya): winrate en dados y coinflip, total apostado, nivel de ludópata, ganado, perdido y si está en la lista negra. También `!winrate`."),
        ("/top [tipo]", "Miembros", "Todos los tops en un solo comando: Wuju Coins (por defecto), kills, muertes, asistencia, skippers, muertes en el primer engage, IP promedio/máxima/mínima, winrate, tareas del staff y coaches (quién da más devoluciones). Los de killboard solo cuentan lo cargado por el staff. También `!topkills`, `!topattend`, `!topdeaths`."),
        ("/stats jugador [usuario]", "Miembros", "Tarjeta pública PLAYER PERFORMANCE de un jugador (por defecto, vos): kills, muertes, peleas, KDA, primer engage, item power, roles más jugados, rol main y actividad en CTA."),
        ("/killboard cargar · conectados · borrar · probar", "Staff / Council (cargar y conectados también Caller y Opinólogo en el hilo de stats de una CTA, con los botones del panel)", "Carga killboards de AlbionBB (sin repetir), los borra o prueba qué datos trae una batalla."),
        ("/ts · `!ts`", "Todos", "Dirección del TeamSpeak de la guild (voleurs.ts356.ovh) y link para descargar TeamSpeak 3."),
        ("/disarray numero", "Miembros", "Cuántos jugadores hacen falta para un nivel de Disarray (sin contar monturas de batalla). Niveles 1 a 67."),
        ("/rolalbion ids", "Gestionar roles", "Crea un rol y se lo da a los participantes de una batalla de AlbionBB."),
    ]),
    ("💰 Economía y timers", [
        ("/tabsell nombre_tab …", "Council / Admin", "Calcula el precio de venta de un tab y arma el panel."),
        ("/deltimer id | material mapa tiempo [tier]", "Miembros registrados, Staff", "Elimina un timer del panel con su ID (el #N del panel) o completando los mismos datos con que lo cargaste."),
        ("/casino apuestas crear enunciado opciones", "Admin / rol autorizado", "Crea una apuesta con Wuju Coins: panel público + hilo. Opciones separadas por coma."),
        ("/casino apuestas apostar opción cantidad", "Todos (dentro del hilo)", "Apuesta Wuju Coins a una opción de una apuesta abierta. Se descuentan al instante."),
        ("/casino apuestas cerrar · /casino apuestas resolver opcion · /casino apuestas cancelar", "Quien creó la apuesta", "Cierra las apuestas, define la opción ganadora (reparte el pozo) o cancela y devuelve todo."),
        ("!dados cantidad", "Habilitado con /eco perms-canal y /eco perms-comando", "Partida de dados de 5 minutos. El panel se publica en el canal definido con `/canal dados`; botón Anotarse (con confirmación). Gana el número más alto y se lleva todo el pozo (empates vuelven a tirar). Máx. 5.000.000; no hay baja."),
        ("/canal dados canal", "Council / Admin", "Define el canal donde se publican los paneles de `!dados`."),
        ("/panel apuestas", "Admin / rol autorizado", "Publica los paneles de apuestas: Top apostado, Top ganado (solo positivos), Top perdido (solo negativos) y la lista negra del casino. Solo aparece gente que sigue en el servidor; al salir se reinician sus datos."),
        ("/addhorautc [categoria]", "Council / Admin", "Crea un canal de voz «🕒 HH:MM UTC» (solo para mirar) que se renombra cada 10 minutos, el máximo que permite Discord de forma segura."),
        ("/split titulo [tab] [city] [rol] [total] [reparacion] [bolsitas] [looters]", "Council / Admin", "Crea un split: panel con botón Cerrar split + hilo con la lista de personas y el cálculo (taxes, total por persona). Al cerrar (solo Council) se acredita a cada persona su parte y a cada looter su tax."),
        ("/split-ava titulo [tab] [city] [rol] [total] [reparacion] [bolsitas] [scouts] [pago_scout]", "Council / Admin", "Igual que /split pero sin looters: cada scout cobra un monto fijo (pago_scout) que se descuenta del total a repartir. Las bolsitas se suman al total. Con `!agregarlistamitad @personas` en el hilo, esas personas cobran la mitad de la parte."),
        ("/editar [id]", "Council / Admin / creador", "(Alternativa al botón «Editar» del panel del split.) Edita un split abierto (usalo dentro de su hilo): datos, montos y taxes, looters (agregar/editar/quitar) y personas o roles. El hilo se actualiza al instante. Si el split ya está cerrado, el Council puede reabrirlo: al «Confirmar edición» se resta a cada persona lo que cobró antes (puede quedar en negativo) y se reparte de nuevo con los datos nuevos."),
        ("/panel cambiomoneda [canal]", "Council / Admin", "Publica dos paneles con tickets: vender Wuju Coins por silver (el Council acepta y retira el balance) y comprar Wuju Coins (depósito + foto; el Council los agrega con doble confirmación)."),
        ("/casino abrir|cerrar", "Council", "Abre o cierra el casino: mientras está cerrado se bloquean /casino dados, /casino coinflip y /casino 1v1."),
        ("/casino limite juego cantidad", "Council", "Pone la apuesta máxima de dados, coinflip o 1v1 (0 quita el límite). Se aplica a las partidas nuevas."),
        ("/registrar usuario_de_albion [usuario]", "Miembros", "Vincula tu cuenta con un personaje de Albion (un personaje solo puede tener un Discord; un Discord puede tener varios personajes). Con `usuario` iniciás el registro de otra persona, pero ella tiene que aceptar desde su cuenta."),
        ("/miembros panel · sin-vincular · fuera-discord [archivo]", "Council / Admin", "Panel con botones de todos los reportes. Miembros con rol y sin personaje de Albion (no lista invitados premium) y jugadores de la guild sin Discord vinculado (no lista alters; con archivo, el mensaje es público)."),
        ("/miembros inactivos · kick-lista · fuera-guild", "Staff / Council / Admin", "Más de 7 días sin conectarse (según el último export de la guild), candidatos a expulsar por motivo (inactivos, menos de 5 CTA, menos de 3 VODs) marcando quién tiene /ausencia, y registrados que ya no están en la guild con opción de expulsarlos."),
        ("/miembros canal-avisos", "Council / Admin", "Canal donde el bot avisa solo cuando un registrado sale de la guild de Albion, con botones Expulsar / Ignorar."),
        ("/limpiar-miembros [dar_public]", "Admin", "Saca el rol Miembro (y da Public) a quienes no tienen cuenta de Albion enlazada, con confirmación. No toca Staff, Council, admins, invitados premium ni aceptados en espera; no borra balance ni estadísticas."),
        ("/tarea crear titulo descripcion [tags] [foto] [cuando] [tiradas]", "Council", "Publica una tarea en el canal de tareas con el botón Tarea terminada (no hay que tomarla). `tiradas` = tiradas de Wujupón que gana quien la termina (0 a 100, por defecto 1; se ven en el panel). `foto` = para terminarla hay que subir una foto, que queda en el log (`/canal logs tareas`). Las tareas automáticas no tienen botón: se cierran solas cuando el bot detecta que se hicieron. `tags` = una o varias personas y/o roles: se etiqueta solo a ellos y solo ellos (y el Council) la pueden terminar; sin tags se etiqueta al Staff y la terminan Staff, Council, Opinólogo o Coaching. `cuando` = HH:MM UTC o +90m para programarla."),
        ("/invitar usuario quien_es personaje_de_albion", "Legacy", "Invita a alguien: indicás su personaje de Albion y confirmás que es tu amigo; se registra, pierde Public, recibe Invitado (con acceso a la economía) y queda registrado quién lo invitó."),
        ("/quien-invito usuario", "Miembros", "Muestra quién invitó a un invitado y el motivo."),
        ("/warning usuario razon", "Staff / Council", "Le pone un warning a alguien (queda guardado quién lo puso y cuándo). La respuesta la ve solo quien lo ejecuta."),
        ("/blacklist agregar motivo [personaje] [usuario] · sacar · listar", "Staff / Council (sacar: solo Council · listar: también Miembros)", "Blacklist de personajes de Albion y cuentas de Discord con motivo. Si alguien en la lista abre un ticket de reclutamiento, el ticket se abre igual pero muestra el aviso con el motivo para todos."),
        ("/exmiembros listar · ver [personaje] [usuario]", "Staff / Council / Reclutador", "Gente que estuvo en la guild de Albion y se fue (historial reconstruido + cada salida nueva, detectada sola). Si un ex-miembro abre ticket de reclutamiento, el ticket se marca como «quiere volver a entrar» y se le pregunta por qué se fue y por qué vuelve."),
        ("/mainrole sync", "Council", "Carga el rol main de cada miembro leyendo los logs de «POSTULACIÓN ACEPTADA» (vale el más reciente; no pisa lo que eligió un reclutador o se cargó a mano). Devuelve un CSV con los que no se pudieron resolver."),
        ("/mainrole set [usuario] [rol]", "Staff / Council / Reclutador", "Cambia a mano el rol main de un miembro. Al aceptar un reclutamiento el reclutador lo elige siempre; /stats muestra en qué % de sus CTA lo jugó."),
        ("/mainrole sin", "Staff / Council / Reclutador", "Lista los miembros de la guild que no tienen rol main cargado."),
        ("/mainrole lista [rol]", "Staff / Council / Reclutador", "Cuántos miembros tienen cada rol main; con un rol (ej: Healer, Dps), quiénes lo tienen como main."),
        ("/warnings usuario", "Staff / Council", "Lista los warnings de una persona con fecha, quién lo puso y motivo (respuesta privada)."),
        ("/warning-top", "Staff / Council", "Top de quién tiene más warnings (lo ve solo quien lo ejecuta)."),
        ("/canal entradas [canal] [desactivar]", "Council / Admin", "Define el canal donde el bot menciona a quien entra al servidor («@persona entró al servidor»), sin bienvenida."),
        ("/canal salidas [canal] [desactivar]", "Council / Admin", "Define el canal donde se registra quién se fue, qué roles tenía y qué cuenta de Albion tenía registrada."),
        ("/reaction-roles crear · agregar · quitar · eliminar · listar", "Council / Admin", "Mensajes de roles por reacción: `crear nombre` publica el panel y `agregar nombre rol emoji` suma un rol. Quien reacciona recibe el rol y al sacar la reacción se lo quita (si ya lo tenía, no pasa nada)."),
        ("/invitados", "Staff", "Lista los invitados actuales con quién los invitó y el motivo."),
        ("/bomb crear|editar|eliminar", "Council", "Define cada bomb: nombre, rol y caller (editar cambia cualquiera de los tres; eliminar borra la bomb y opcionalmente saca el rol)."),
        ("/bomb agregar|sacar bomb usuario", "Staff / Reclutador / Council", "Agrega o saca a alguien de una bomb: le da o le quita el rol y queda guardado quién lo agregó."),
        ("/bomb cargar bomb", "Staff / Reclutador / Council", "Anota en la lista de la bomb a todos los que ya tienen su rol pero no fueron agregados con el comando (quedan como agregados por quien lo usa)."),
        ("/bomb listar [bomb]", "Staff / Reclutador / Council / Callers", "Lista las bombs (rol, caller, integrantes) o los integrantes de una, con quién los agregó."),
        ("/invitar-premium usuario quien_es personaje_de_albion", "Staff / Council", "Invitación premium: se registra, pierde Public (e Invitado), recibe Miembro y queda registrado quién lo invitó."),
        ("/invitados-premium", "Staff", "Lista los invitados premium actuales con quién los invitó y el motivo."),
        ("/info tema", "Todos", "Explica cómo funciona un sistema del servidor (invitados, warnings, casino, economía y zvz-vods)."),
        ("/mi_registro", "Miembros", "Ver tu personaje vinculado."),
        ("/desvincular", "Council / Admin", "Quita el personaje vinculado a tu propia cuenta (con confirmación). Los miembros piden al staff que use /admin_desvincular."),
        ("/admin_registro · /admin_desvincular · /admin_vincular", "Staff / Council / Admin", "Ver los personajes de un miembro, retirarlos, o vincular a mano sin que la persona acepte (queda auditado)."),
        ("/sincronizar-apodos [solo_ver]", "Staff / Council / Admin", "Revisa que el apodo de cada miembro registrado sea su personaje de Albion y corrige los que no coinciden (`solo_ver:true` solo muestra qué cambiaría)."),
        ("/recuperar-lista", "Staff / Council / Admin", "Lista los últimos 5 miembros registrados que se fueron del servidor (se guardan sus datos; el sexto pisa al más viejo)."),
        ("/recuperar persona", "Staff / Council / Admin", "Si alguien de esa lista volvió al servidor, le devuelve su registro de Albion, sus roles y su apodo. Solo funciona de a una persona y únicamente si ya volvió."),
        ("/sincronizar-registros", "Staff / Council / Admin", "Busca en Albion el ID, servidor y guild de los registros que quedaron solo con nombre (p. ej. vinculados cuando la API no respondía) y lista los que no pudo verificar."),
        ("/estado-api", "Admin", "Revisa si la API de Albion está respondiendo en cada región (búsqueda de jugadores y lista de la guild), cuánto tarda, el estado de la lista guardada en el bot y cuántos registros/reclutas quedaron pendientes."),
        ("/panel coaching", "Council / Admin", "Publica el panel de coaching: el botón abre un post por persona en el foro de VODs (lo pueden usar Observación y Miembros). Cada VOD (link o video) genera una tarea en el canal del coach de su rol (Dps, Tank, Supp, Healer) y un panel debajo del video con el botón **Puntuar**: el coach de ese rol pone la nota (1 a 10) y la devolución, el VOD queda listo y cobra su tirada. Ya puntuado, el jugador puede apretar **Pedir segunda opinión** (una vez por VOD): se etiqueta al coach de su rol, otro coach propone una nota y solo se cambia si la autoriza el Council; Observación debe subir 3 por semana (lunes a domingo, UTC)."),
        ("/coaching reporte [semana] [publico]", "Council / Staff / Coaching / Opinólogo", "Quién cumplió los 3 VODs semanales (en curso o anterior), quién no, y cuántos VODs subió cada persona (total histórico). Los miembros sin Observación aparecen aparte. Con `publico` la respuesta la ve todo el canal."),
        ("/coaching sin-vods [publico]", "Council / Staff / Coaching / Opinólogo", "Los de Observación que nunca subieron un VOD: nick de Albion, hace cuánto están en la guild, asistencia a CTA desde que entraron (killboard y anotados) y si tienen post. Con `publico` la respuesta la ve todo el canal."),
        ("/coaching notas [usuario]", "Miembros (las propias) · Staff / Coaching / Opinólogo / Council (las de otro)", "Promedio de las notas (1 a 10) que pusieron los coaches a los VODs del jugador y sus últimas notas. Escala: 7 cumplió su papel, 8-9 más de lo esperado, 10 gameplay de core member. Cada video con nota le da 1 tirada de Wujupón al coach que hizo la review (se cobra al puntuar con el botón del VOD; cambiar la nota no vuelve a pagar). También sale en /stats."),
        ("/coaching nota-lista mayor_a menor_a", "Staff / Coaching / Opinólogo / Council", "Lista de jugadores con promedio de nota de coaching entre esos dos números (incluidos), de mayor a menor."),
        ("/coaching notas-coaches [coach]", "Staff / Coaching / Opinólogo / Council", "Promedio de las notas que pone cada coach y cuántas puso."),
        ("/coaching mis-vods", "Miembros", "Cuántos VODs subiste esta semana y cuántos te faltan para el mínimo (si tenés el rol Observación)."),
        ("/canal registro · /registro_obligatorio", "Council / Admin", "Canal de avisos de registros / exigir (o no) estar registrado para usar los comandos de miembros."),
        ("/canal miembros canal [desactivar] [guild]", "Council / Admin", "Renombra un canal de voz a 'Smogg N/300' (o 'Smogged N/300' con guild) con los miembros de la guild en el juego; se actualiza solo cada 30 min."),
        ("/casino ban usuario", "Council", "Bloquea a una persona del casino; si lo usás de nuevo con la misma persona, la saca de la lista."),
        ("/casino 1v1 usuario cantidad", "Miembros", "Retá a alguien a un duelo de cara o cruz (si lo rechaza o lo deja vencer, el bot lo cargada públicamente): la persona retada acepta o rechaza y el que sale se queda con todo. Sin tope (hasta tu balance); la persona retada tiene que tener al menos lo apostado. Se habilita en un canal con /eco perms-canal (como dados y coinflip). Con el casino cerrado no se pueden crear duelos nuevos, pero sí aceptar los ya creados."),
        ("!coinflip cantidad [cara|cruz]", "Habilitado con /eco perms-canal y /eco perms-comando", "Desafío de cara o cruz de 5 minutos (podés elegir tu lado con `!coinflip 5k cruz` o `/casino coinflip cantidad lado`; si no, sos cara y quien acepta toma el otro): lo acepta UNA persona y el que sale se queda con todo. Solo uno vivo a la vez (igual que !dados); el panel queda en el canal donde lo creás."),
        ("/casino apuestas todo opción", "Todos (dentro del hilo)", "Apuesta TODO tu saldo a una opción de una apuesta abierta, con confirmación."),
        ("/panel shop [canal]", "Council", "Publica el Top Vendedores y el panel de compra del shop de la guild (botón Comprar → ticket con Seller)."),
        ("/canal logs guildshop [canal]", "Council", "Define el canal donde se registra cada transacción del Guild Shop."),
        ("/eco set-balance usuario cantidad", "Admin", "Deja el balance de una persona exactamente en ese número."),
        ("/eco eco-stats", "Staff", "Muestra el total de Wuju Coins cargado en el servidor."),
        ("/eco historico-bal reset", "Admin", "Pone en cero el Balance histórico de todos (no toca los balances)."),
        ("/eco embo icono emoji", "Admin", "Cambia el icono del embo (emoji del servidor o común); 'quitar' vuelve a 🍾."),
        ("/top tipo:embo", "Miembros", "Quién debe más embo (balance negativo), de la mayor deuda a la menor."),
        ("/top tipo:wujupon", "Miembros", "Quién más ganó con Wujupón: Wuju neto (premios − cartas malas) + silver entregado."),
        ("/top tipo:rolsec", "Miembros", "Los que menos juegan su rol main: % de sus CTA cerradas en las que jugaron el main (mínimo 5 CTA) y qué rol juegan más."),
        ("/eco embo importar-historico archivo", "Admin", "Carga al balance de embo todos los movimientos del archivo a los jugadores registrados con ese nick y lista los no encontrados (sin duplicar si se sube dos veces)."),
        ("/eco embo cargar-dia archivo smogged [fecha]", "Staff", "Carga las embotelladas de los logs de Smogg y Smogged (los dos juntos): sin fecha, todos los días anteriores a hoy (UTC) sin repetir lo ya cargado; con fecha, solo ese día. Lista los no encontrados y cierra los encargos diarios."),
        ("/verhistorial [usuario] [completo]", "Todos / Staff", "Tus últimos 20 movimientos de Wuju Coins por DM. Con `completo:true` te llega TODO el historial como archivo CSV, solo visible para vos en el canal. El staff puede ver los de otra persona."),
        ("/timeradd material mapa tiempo [tier]", "Miembros registrados", "Agrega un timer (hora UTC en que sale; si ya hay uno igual con el mismo material, mapa, tier y hora, no lo duplica) al panel que corresponde: Nodos, Vortex y Cores o Dragones. Los paneles se ordenan solos por hora y etiquetan a quien puso el timer. Cada línea muestra en cuánto sale (timestamp de Discord) y la hora UTC fija."),
    ]),
    ("🎁 Sorteos y roles", [
        ("/sorteo premio tiempo [ganadores]", "Staff / Council", "Crea un sorteo con botón para anotarse; elige ganadores reales y sin repetir."),
        ("/list_role rol", "Staff / Council / Admin", "Lista los miembros que tienen un rol."),
        ("/addroll-list", "Council / Admin", "Crea un rol (si no existe) y se lo da a varias personas."),
    ]),
    ("⚙️ Administración", [
        ("/panel reclutamiento", "Administradores", "Publica el panel de reclutamiento en este canal."),
        ("/panel foco", "Administradores", "Publica el panel de tickets de Foco Donor en este canal."),
        ("/borrar", "Council / Admin", "Borra los últimos 100 mensajes del canal donde lo uses (no toca fijados ni los paneles del bot)."),
        ("/help", "Todos", "Muestra esta lista."),
    ]),
]


# ============================================================
# Quién puede usarlo
# ============================================================
# Palabras del texto «quién» → audiencia. Lo que no es un rol fijo (lo configura /eco, el creador de algo, etc.) es «todos».
_AUDIENCIAS = [
    ("todos", "todos"), ("habilitado con", "todos"), ("quien creo", "todos"), ("creador", "todos"),
    ("rol autorizado", "todos"), ("miembro", "miembro"), ("staff", "staff"), ("council", "council"),
    ("admin", "admin"), ("caller", "caller"), ("reclutador", "reclutador"), ("coaching", "coaching"),
    ("opinologo", "opinologo"), ("content creator", "content"), ("legacy", "legacy"), ("gestionar roles", "gestionar_roles"),
]


def _plano(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return text.lower()


def audiencia(quien: str) -> set:
    """Claves de audiencia que nombra un texto «quién» (vacío si no se entiende)."""
    plano = _plano(quien)
    return {clave for palabra, clave in _AUDIENCIAS if palabra in plano}


_REGLAS = {
    "todos": lambda m: True,
    "miembro": permisos.is_member,
    "staff": permisos.is_staff,
    "council": permisos.is_council_or_admin,
    "admin": permisos.is_owner_or_admin,
    "caller": lambda m: permisos.has_any_role(m, permisos.CALLER_ROLE_ID),
    "reclutador": lambda m: permisos.has_any_role(m, permisos.RECRUITER_ROLE_ID),
    "coaching": lambda m: permisos.has_any_role(m, permisos.COACHING_ROLE_ID),
    "opinologo": lambda m: permisos.has_any_role(m, permisos.OPINOLOGO_ROLE_ID),
    "content": lambda m: permisos.has_any_role(m, permisos.CONTENT_CREATOR_ROLE_ID),
    "legacy": lambda m: permisos.has_any_role(m, permisos.LEGACY_ROLE_ID),
    "gestionar_roles": lambda m: bool(getattr(getattr(m, "guild_permissions", None), "manage_roles", False)),
}


def puede_ver(member, quien: str) -> bool:
    if permisos.is_owner_or_admin(member):
        return True
    return any(_REGLAS[clave](member) for clave in audiencia(quien))


# ============================================================
# Qué comandos existen
# ============================================================
def comandos_de(entrada: str) -> list:
    """Comandos que nombra una ficha: [("/", "compo"), ("!", "ts")]. «/compo crear · listar» → solo /compo."""
    out = []
    for parte in entrada.split("·"):
        m = re.match(r"\s*([/!])([\w\-]+)", parte)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def cargada(entrada: str, slash: set, prefijo: set) -> bool:
    """La ficha se muestra si alguno de sus comandos está cargado."""
    return any((name in slash) if kind == "/" else (name in prefijo) for kind, name in comandos_de(entrada))


def comandos_cargados(tree, guild) -> dict:
    """{nombre: comando} de los comandos de barra de primer nivel cargados en el árbol (del servidor y globales)."""
    out = {}
    for g in (guild, None):
        try:
            for cmd in tree.get_commands(guild=g):
                out.setdefault(cmd.name, cmd)
        except Exception as exc:
            print(f"⚠️ /help no pudo leer los comandos cargados: {exc!r}")
    return out


def _permite_por_discord(member, cmd) -> bool:
    """Respeta los permisos por defecto que el comando pide en Discord (si pide alguno)."""
    pedidos = getattr(cmd, "default_permissions", None)
    if pedidos is None or permisos.is_owner_or_admin(member):
        return True
    tiene = getattr(member, "guild_permissions", None)
    try:
        return tiene is not None and pedidos <= tiene
    except Exception:
        return True


# ============================================================
# Armado
# ============================================================
def secciones_para(member, cargados: dict, prefijo: set) -> list:
    """Secciones con las fichas que esta persona puede usar, más «Otros comandos» con los que no tienen ficha."""
    slash = set(cargados)
    out = []
    for titulo, fichas in SECCIONES:
        visibles = [f for f in fichas if cargada(f[0], slash, prefijo) and puede_ver(member, f[1])]
        if visibles:
            out.append((titulo, visibles))
    con_ficha = {name for _, fichas in SECCIONES for f in fichas for kind, name in comandos_de(f[0]) if kind == "/"}
    otros = [(f"/{name}", "", str(getattr(cmd, "description", "") or ""))
             for name, cmd in sorted(cargados.items()) if name not in con_ficha and _permite_por_discord(member, cmd)]
    if otros:
        out.append(("🧩 Otros comandos", otros))
    return out


def _partes(lines: list, limite: int = 3900) -> list:
    """Agrupa líneas en textos de hasta `limite` caracteres (una descripción de embed admite 4096)."""
    grupos, actual, usado = [], [], 0
    for line in lines:
        if actual and usado + len(line) + 2 > limite:
            grupos.append(actual); actual, usado = [], 0
        actual.append(line); usado += len(line) + 2
    if actual:
        grupos.append(actual)
    return grupos


def embeds(secciones: list) -> list:
    out = []
    for titulo, fichas in secciones:
        lines = [f"**{cmd}** · _{who}_\n{text}" if who else f"**{cmd}**\n{text}" for cmd, who, text in fichas]
        for i, parte in enumerate(_partes(lines)):
            out.append(discord.Embed(title=titulo if i == 0 else f"{titulo} (sigue)", description="\n\n".join(parte),
                                     color=discord.Color.blurple()))
    if not out:
        out.append(discord.Embed(title="Comandos del bot de Smogg", description="No encontré comandos para mostrarte.",
                                 color=discord.Color.blurple()))
    out[0].set_author(name="Comandos del bot de Smogg")
    out[-1].set_footer(text="Ves los comandos que podés usar. Si te falta alguno, es porque necesita un rol que no tenés.")
    return out


def en_mensajes(lista: list) -> list:
    """Discord permite hasta 10 embeds y 6000 caracteres por mensaje: se manda en grupos que entren."""
    groups, current, used = [], [], 0
    for emb in lista:
        size = len(emb)
        if current and (len(current) >= 10 or used + size > 5500):
            groups.append(current); current, used = [], 0
        current.append(emb); used += size
    if current:
        groups.append(current)
    return groups

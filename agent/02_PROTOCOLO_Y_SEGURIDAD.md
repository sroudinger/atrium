# 02 · Protocolo ATRIUM v1 y seguridad

## 1. Identidad
- **ID visible:** `identidad.id_de(identidad.semilla_equipo())` → `XXXX-XXXX-XXXX-XXXX` (hexadecimal en mayúsculas). Se recalcula siempre; no se guarda como fuente de verdad.
- **Clave:** Ed25519 en `identidad.key`. Es lo que prueba quién es.
- **Nombre:** lo elige el usuario; 1–32 caracteres, sin saltos de línea. No es único.
- **Alias:** nombre local que yo pongo a otro ID; se guarda en `pares.json` y nunca se envía.
- Límites: reinstalar el sistema operativo o clonar discos puede cambiar o duplicar el ID.

`pares.json`: `{"<id>": {"nombre":…, "alias":null, "publica":"<hex>", "huella_tls":"<hex o null>", "bloqueado":false}}`.

Si llega un ID conocido con **otra** clave o huella: no conectar; mostrar "La identidad de este equipo cambió" y exigir emparejar de nuevo. Nunca reemplazar en silencio.

## 2. Descubrimiento (UDP 47820)
JSON de máximo 512 bytes, cada 3 s: `{"app":"atrium","v":1,"t":"hola","id":…,"nombre":…,"puerto":47821,"sala":"Nombre del proyecto" o null}`. Al cerrar: `"t":"adios"`.
- Enviar a `255.255.255.255` desde un socket por cada IPv4 de `socket.gethostbyname_ex(socket.gethostname())[2]` (equipos con varias tarjetas).
- La IP es la del remitente del datagrama, no la del JSON.
- Nodo perdido tras 10 s sin `hola`.
- Ignorar: el propio ID, JSON inválido, otra `v`, datagramas grandes.
- Es solo una pista: nada se autoriza por descubrimiento.
- **Obligatorio:** botón "Conectar por IP" para redes que bloqueen la difusión.

## 3. Conexión TCP + TLS
Todo nodo escucha siempre en 47821 con `certificado.contexto_servidor`. Quien conecta usa `contexto_cliente` y calcula la huella del certificado recibido. Si ya la tiene fijada para ese ID y no coincide: cerrar **antes** de enviar nada. Máximo 16 conexiones entrantes; 5 s para TLS y 10 s para autenticarse (120 s si hay diálogo de emparejamiento). Keepalive de aplicación: `ping`/`pong` cada 5 s; desconectar a los 20 s sin tráfico.

Tramas: `nucleo/tramas.py`. Cabecera JSON con `t`; el binario va en el cuerpo. Máximo 8 MB por trama.

## 4. Autenticación y emparejamiento
C = quien conecta, S = quien escucha.

| # | Sentido | Cabecera |
|---|---|---|
| 1 | C→S | `auth.hola {v:1, id, nombre, pub, compromiso}` con `compromiso = sha256(nonce_c)` en hex |
| 2 | S→C | `auth.reto {id, nombre, nonce_s}` |
| 3 | C→S | `auth.prueba {nonce_c, firma}` |
| 4 | S→C | `auth.ok {}` o `error {codigo}` |

Valores binarios en hex; nonces de 32 bytes con `os.urandom`. S verifica compromiso y firma (`identidad.verificar`, con la huella de **su propio** certificado; C firma con la huella que **observó**). Si hay un intermediario, la firma no cuadra.

Primera vez (S no tiene ese `id`+`pub`, o C no tiene la huella): ambos muestran `codigo_emparejamiento(huella, pub_c, nonce_c, nonce_s)`. Los dos usuarios comparan los 6 dígitos (en voz alta) y pulsan "Coinciden". S envía `auth.ok` solo tras su confirmación. C guarda la huella solo tras la suya y tras recibir `auth.ok`; si C pulsa "No coinciden", cierra.

Un solo diálogo de emparejamiento a la vez; otros intentos reciben `error {codigo:"ocupado"}`. Tres rechazos a un mismo ID o IP: ignorarlo 10 minutos.

## 5. Permisos (solo en el anfitrión)
`proyecto.json`: `{"id_proyecto", "nombre", "raiz", "permisos": {"<id>": "ver"|"editar"}}`. El anfitrión es el administrador; no figura en la lista. Sin entrada = sin acceso. **Nunca** se envía ni se sincroniza este archivo.

| Acción | ver | editar | anfitrión |
|---|---|---|---|
| Árbol, abrir, cursor, chat de sala, voz | sí | sí | sí |
| Editar, crear, renombrar, borrar | no | sí | sí |
| Pedir ejecución | no | sí (con aprobación) | ejecuta directo |
| SQLite compartida | según su permiso propio de BD | | total |
| Restaurar versiones, cambiar permisos | no | no | sí |

El anfitrión comprueba el permiso **en cada mensaje**, con el ID autenticado de la conexión. Cualquier campo `autor` o `id` enviado por el invitado se ignora. Ocultar botones en el invitado es comodidad, no seguridad.

## 6. Mensajes de sesión (I = invitado, A = anfitrión)
Todo mensaje no listado, o con campo ausente o de tipo erróneo, se rechaza con `error {codigo:"mensaje_invalido"}`; tres seguidos cierran la conexión. Peticiones con respuesta llevan `rid` (entero) que la respuesta repite.

| `t` | Sentido | Campos / cuerpo |
|---|---|---|
| `ses.unir` | I→A | `rid` |
| `ses.bienvenida` | A→I | `rid, id_sesion, id_proyecto, nombre, permiso, arbol, miembros` |
| `ses.permiso` | A→I | `permiso` (`ver`,`editar`,`ninguno`) |
| `ses.fin` | A→I | `motivo` |
| `ses.miembros` | A→I | `miembros:[{id,nombre,permiso,archivo}]` |
| `arbol.cambio` | A→I | `op` (`crear`,`renombrar`,`borrar`), `nodo, nodo_nuevo` |
| `arc.abrir` | I→A | `rid, ruta` |
| `arc.estado` | A→I | `rid, ruta, doc_id, modo` (`texto`,`solo_lectura`,`imagen`,`binario`), `marcas`; cuerpo = update completo, texto UTF-8 o bytes de imagen |
| `arc.cerrar` | I→A | `doc_id` |
| `arc.update` | ambos | `doc_id`; A→I añade `autor, hora`; cuerpo = update |
| `arc.cursor` | ambos | `doc_id, pos, sel` (caracteres); A→I añade `id` |
| `arc.marcas` | A→I | `doc_id, marcas:[[id,hora] por línea]` (máx. 1 vez/s) |
| `fs.crear` | I→A | `rid, ruta, es_carpeta` |
| `fs.renombrar` | I→A | `rid, ruta, nueva` |
| `fs.borrar` | I→A | `rid, ruta` |
| `ok` / `error` | A→I | `rid` · `codigo, mensaje` |
| `hist.pedir` / `hist.lista` | I→A / A→I | `rid, ruta, antes_de` · `entradas` (50) |
| `hist.ver` / `hist.contenido` | I→A / A→I | `rid, actividad_id` · cuerpo JSON `{antes, despues}` |
| `chat.sala` | ambos | `texto` (≤ 4000); A añade `id, hora` |
| `chat.directo` | entre dos nodos | `texto, mid`; respuesta `chat.recibido {mid}` |
| `run.pedir` | I→A | `rid, ruta` |
| `run.estado` | A→I | `rid, estado` (`aprobada`,`rechazada`,`terminada`), `codigo_salida`; cuerpo = salida |
| `bd.esquema` | I→A | `rid` |
| `bd.consulta` | I→A | `rid, sql` (≤ 20000) |
| `bd.resultado` | A→I | `rid, columnas, filas, truncado, afectadas` |
| `bd.permiso` | A→I | `permiso` (`consultar`,`modificar`,`ninguno`) |
| `voz.unir` / `voz.clave` | I→A / A→I | `rid` · `indice, clave, puerto` |
| `voz.salir` | I→A | — |

Límite por invitado: 200 mensajes/s y 4 MB/s; superarlo cierra la conexión.

## 7. Sincronización sin pérdidas
1. Solo el anfitrión crea el documento inicial desde disco. El invitado parte de `Documento()` vacío y aplica el update completo. Si el invitado insertara texto inicial, el contenido se **duplicaría**.
2. `doc_id` (uuid4) es nuevo en cada sesión. Al reconectar, el invitado descarta todos sus documentos y vuelve a abrirlos. Mezclar documentos de sesiones distintas duplica texto.
3. No hay edición sin conexión: al perderla, los editores pasan a solo lectura con aviso.
4. El anfitrión, al recibir `arc.update`: comprueba permiso y suscripción → `aplicar_remoto` (si lanza `UpdateInvalido`, cierra esa conexión y **reconstruye** el documento desde su texto actual con nuevo `doc_id`, reenviando `arc.estado` a los demás) → actualiza marcas, historial y guardado → reenvía el mismo cuerpo a los demás suscriptores, no al autor.
5. TCP garantiza el orden. No reordenar ni descartar updates.

## 8. Contenido que no sale
En invitados: documentos, imágenes y resultados solo en RAM; ningún "guardar como", exportar o arrastrar; portapapeles interno al copiar y cortar (`restringido=True`); pegar desde fuera sí está permitido. Los resultados SQL y los mensajes con código usan las mismas reglas. Sin vista previa web en invitados (un navegador permite copiar y guardar).

Esto **dificulta** la extracción, no la impide: quedan capturas, fotos, memoria de paginación del sistema y clientes modificados. No afirmar lo contrario en la interfaz ni en la tesis.

## 9. Voz
UDP 47860, en estrella por el anfitrión. PCM 16 kHz, mono, int16, bloques de 320 muestras (20 ms, 640 bytes). Paquete: `b"ATV1"` + índice (1 byte) + secuencia (8 bytes big-endian) + AES-256-GCM(PCM); nonce = `000` (3 bytes) + índice + secuencia (12 bytes); datos asociados = los 13 primeros bytes. Clave aleatoria por sesión enviada en `voz.clave` por TLS; cada entrada recibe un índice **nunca reutilizado** con la misma clave (al llegar a 255, renovar la clave para todos). Al expulsar a alguien, renovar la clave. El anfitrión descarta paquetes con índice desconocido, IP distinta de la de la conexión TCP, etiqueta inválida o secuencia no creciente (registra la dirección UDP del primer paquete válido). El invitado envía un paquete vacío cada 2 s para mantener la dirección aunque esté en silencio.

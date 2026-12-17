# Design & Decision Record (DDR)
**GreenField Technologies | IoT Systems Design (UNAL 4201327) — Proyecto SoilSense**

**Integrantes del equipo:**
1. Mateo Duque Gaviria
2. Juan Esteban Villada

| Versión | Fecha | Cambios |
|---|---|---|
| 1.0 | 2026-12-01 | Lab 1 completo: caracterización RF, ADR-001, mapeo ISO/IEC 30141, línea base de alcance. |
| 1.1 | 2026-12-03 | Lab 2 completo: malla Thread de 3 routers, direcciones, costo por salto, prueba del tractor, ADR-002, roles Thread (Functional viewpoint). |
| 1.2 | 2026-12-03 | Lab 3 completo: CoAP/CBOR, Observe, órdenes CON a la válvula, válvula dormida, tablero, ADR-003, ADR-004, contratos de la API en el ASD, diseño seguro de la válvula. |
| 1.3 | 2026-12-04 | Lab 4 completo: sensor DS18B20 real, calidad de lectura, sensor muerto vs nodo muerto, confiabilidad, contrato con exactitud y frescura, primera auditoría de confiabilidad (§9), Tarea F. |
| 1.4 | 2026-12-15 | Lab 5: Border Router (ESP32-S3 + RCP), OMR/SLAAC, NAT64, prueba con el OTBR apagado, ADR-005, Tablas A.3 y A.4 de ISO/IEC 30141. |
| 1.5 | 2026-12-15 | Lab 6: CoAPS (DTLS 1.2 PSK), STRIDE, costo del handshake y de los bytes, captura del cable, ADR-006, RAID gestión de acceso, auditoría §9 con 7 filas. |
| 1.6 | 2026-12-15 | Lab 7: `/sys/health` (OMD), puente CoAP → MQTT (RAID intercambio), flota en Grafana, simulacros en rojo, ADR-007, punto de vista Usage. |
| 1.7 | 2026-12-17 | Lab 8 y versión final: Golden Master v1.0.0, suite de punta a punta 10/10, simulacros del caos, ADR-008, go/no-go, inventario de datos, caso de negocio, §8 con 6 puntos de vista, §9 final, §10 (Tabla 12). Pendientes declarados: arranque en frío, prueba de 12 h, video. |

> Documento vivo: cada laboratorio actualiza las secciones correspondientes. La evidencia
> de cada laboratorio (logs crudos, datos, gráficas, capturas y scripts) está en
> [`lab1/`](lab1/), [`lab2/`](lab2/), [`lab3/`](lab3/), [`lab4/`](lab4/), [`lab5/`](lab5/),
> [`lab6/`](lab6/), [`lab7/`](lab7/), [`lab8/`](lab8/) y [`hardware/`](hardware/); el índice de
> cada una está en los Anexos A–H.
>
> **Política de evidencia:** cada número de este documento cita su log o su captura. Lo que se
> midió en la consola del compañero y no quedó en un log de este repositorio se marca como
> *bitácora de Juan*. Lo que no se midió se dice así ("no realizado", "no cronometrado") y
> nunca se completa con un valor estimado presentado como medido.
>
> **Logs publicados:** los logs de los Labs 5–8 se limpiaron de códigos de escape de la terminal
> (colores, títulos de ventana), y **la PSK del equipo se reemplazó por `<clave-del-equipo>`**,
> para que el repositorio cumpla lo mismo que se verificó en el Lab 8 (`git grep` sin la clave).

---

## 1. Visión general del sistema

*   **Tipo de sistema:** [ ] Component (Lab 1-2) | [ ] System (Lab 3-6) | [x] Environment (Lab 7-8)
*   **Descripción:** Nodo inalámbrico basado en ESP32-C6 (RISC-V, radio IEEE 802.15.4 a
    2,4 GHz) con Zephyr RTOS y OpenThread, firmware [`firmware/lab1_radio`](../lab1_radio).
    En el Lab 1 se caracteriza el enlace radio entre dos nodos — canal, ruido, RSSI y pérdida
    de paquetes contra distancia — para fijar el umbral de confiabilidad y el espaciamiento
    que después determina el número de nodos y el costo de una finca de SoilSense.
*   **Estado final (Lab 8, v1.0.0):** una flota de nodos ESP32-C6 en malla Thread que miden la
    temperatura del suelo (DS18B20) y manejan una válvula. Exponen `/env/temp`, `/act/valve` y
    `/sys/health` por **CoAPS** (DTLS 1.2 PSK) y salen a Wi-Fi por un **Border Router**
    (ESP32-S3 + RCP ESP32-C6, NAT64). Un **puente CoAP → MQTT** alimenta un broker local con
    InfluxDB y **Grafana**. El firmware se congeló como **Golden Master v1.0.0**: reunión
    automática a la red, watchdog, límite de tasa y válvula que falla cerrada.

### Placas e identificadores

`ot extaddr` es aleatorio: OpenThread lo regenera en cada `factoryreset`, y por eso cambió
entre el día 1 y el día 2. Como identificador permanente de cada placa usamos el
**EUI-64** de fábrica (`ot eui64`), y registramos también el `extaddr` de cada sesión para
poder relacionarlo con los logs.

| Placa | Hardware (reportado por esptool) | EUI-64 (permanente) | extaddr día 1 | extaddr día 2 | Rol (día 2) | RLOC16 (día 2) |
|---|---|---|---|---|---|---|
| **A** | ESP32-C6 QFN40, rev v0.0, MAC 40:4c:ca:48:ad:b4 | `404ccafffe48adb4` | `9af59aabf25129f7` | `e272ee974ec626b9` | leader | `0x2c00` |
| **B** | ESP32-C6 Super Mini (ESP32-C6FH4, QFN32, rev v0.2, 4 MB flash integrada), MAC 10:51:db:1b:f8:34 | `1051dbfffe1bf834` | `a66173f981c666cb` | `260e22e9c093ade2` | router | `0x6c00` |

**Software:** Zephyr `2f0bc11264a8` (v4.4.0-13939), Zephyr SDK 1.0.1, board
`esp32c6_devkitc/esp32c6/hpcore`; la placa B (Super Mini) se compiló con
`-DEXTRA_CONF_FILE=usb_console.conf -DEXTRA_DTC_OVERLAY_FILE=usb_console.overlay`.

**Red del día 2 (medición oficial):** `OpenThread-76a8`, PAN ID `0x76a8`, **canal 25**,
prefijo mesh-local `fd00:aa33:5f93:1fa6::/64`.

### Placas del Lab 2 (malla de 3 nodos, firmware `lab2_mesh`)

Las tres placas se conectaron por el USB nativo (USB-Serial/JTAG), así que todas se
compilaron con `usb_console.conf/.overlay`. Los `extaddr` son los de después de
`ot factoryreset` (2026-12-02).

| Placa | Puerto | Hardware | EUI-64 | extaddr (Lab 2) | Rol | Router ID / RLOC16 |
|---|---|---|---|---|---|---|
| **A** | ttyACM0 | ESP32-C6 QFN40 rev v0.0 (la A del Lab 1) | `404ccafffe48adb4` | `aa75f3fdd35a1eae` | leader | 55 / `0xdc00` |
| **B** | ttyACM1 | ESP32-C6FH4 Super Mini rev v0.2 (la B del Lab 1) | `1051dbfffe1bf834` | `82cf0afbbe91fbc9` | router (relay) | 60 / `0xf000`; después de reingresar: **48 / `0xc000`** |
| **C** | ttyACM2 | ESP32-C6 QFN40 rev v0.2 (**nueva**), MAC ac:eb:e6:da:33:d0 | `acebe6fffeda33d0` | `1adc06d19ddca89c` | router | 53 / `0xd400` |

**Red del Lab 2:** `OpenThread-6f2a`, PAN ID `0x6f2a`, **canal 25** (ADR-001; el dataset
codifica `0x19`), prefijo mesh-local `fd0c:5cc0:af9c:3d80::/64`, TX 0 dBm en las tres
(todo en un escritorio).

### Placas del Lab 3 (CoAP, firmware `lab3_coap`)

| Papel | Placa | Puerto | EUI-64 | ML-EID | Rol Thread |
|---|---|---|---|---|---|
| **C** (cliente / gateway) | A de los Labs 1–2 (QFN40 rev v0.0) | ttyACM0 | `404ccafffe48adb4` | `fd24:cc30:f5a1:7be4:748b:729a:a0c0:23c5` | leader |
| **S** (sensor + válvula) | C del Lab 2 (QFN40 rev v0.2) | ttyACM1 | `acebe6fffeda33d0` | `fd24:cc30:f5a1:7be4:49d3:ea10:1c39:4e10` | router; SED en la Tarea E |

**Red del Lab 3:** `OpenThread-816c`, PAN ID `0x816c`, **canal 25** (ADR-001), prefijo
mesh-local `fd24:cc30:f5a1:7be4::/64`, TX +20 dBm (valor por defecto del firmware; no se
cambió). Ambas placas se compilaron con `usb_console.conf/.overlay` en `build_usb/`.

### Placas del Lab 4 (sensor real, firmware `lab4_sensors`)

| Papel | Placa | Puerto | Sensor | ML-EID | Rol Thread |
|---|---|---|---|---|---|
| **S** (nodo de campo) | QFN40 rev v0.2 (`acebe6fffeda33d0`) | ttyACM0 | **DS18B20 impermeable** (1-Wire): rojo → 3V3, negro → GND, amarillo → GPIO18, con el pull-up interno | `fd73:c03d:282a:2db2:b28b:f95c:7757:79a6` | router |
| **C** (cliente) | QFN40 rev v0.0 (`404ccafffe48adb4`) | ttyACM1 | ninguno (temperatura simulada) | `fd73:c03d:282a:2db2:e9d2:e2a2:b9f0:b5dc` | leader |

Cableado (evidencia de la Tarea A):

| Placa S | Sonda conectada |
|---|---|
| ![Placa S](lab4/cableado_1.png) | ![Cableado de la sonda DS18B20](lab4/cableado_2.png) |

**Red del Lab 4:** `OpenThread-6c54`, PAN ID `0x6c54`, **canal 25** (ADR-001), prefijo
`fd73:c03d:282a:2db2::/64`, TX +20 dBm (por defecto). S se compiló con
`-DEXTRA_DTC_OVERLAY_FILE="usb_console.overlay;sensors/ds18b20.overlay"` (`build_s/`) y C sin
overlay de sensor (`build_c/`).

---

### Placas de los Labs 5–8 (Border Router, CoAPS, telemetría y Golden Master)

Los Labs 5 a 8 se ejecutaron el **2026-12-15** con un banco de **cuatro placas repartidas
entre los dos portátiles del equipo**: tres cables USB de datos y uno solo de alimentación.
El RCP no tiene consola, así que va en el cable de alimentación.

![Las cuatro placas del banco](hardware/01_hardware_4_placas_c6_s3.jpg)

| Papel (Labs 5–8) | Nombre en el tablero (Labs 7–8) | Placa | Identificadores | Conectada a | Firmware por lab |
|---|---|---|---|---|---|
| **RCP** (radio del OTBR) | — | ESP32-C6-WROOM-1 DevKit (puertos CH343 + USB nativo) | — (sin consola) | Cable de **solo alimentación** | `lab5_rcp` (Labs 5–8, sin cambios) |
| **OTBR** (host) | — | **ESP32-S3-N16R8** (16 MB de flash, 8 MB de PSRAM octal) | Wi-Fi: `10.227.100.62`, `fe80::d605:92ff:fe7b:3028` | PC de Juan (puente CH343) | `lab5_border_router`; desde el Lab 8 con `autostart.conf` |
| **S** (sensor + válvula) | `north` | ESP32-C6 QFN40 rev v0.2, 4 MB de flash integrada ("MAN4"), MAC `e8:f6:0a:fd:28:a4`, **con la sonda DS18B20 en GPIO18** | ML-EID `fde5:9930:380c:6952:1032:e7e2:1e0b:4c4b` · OMR `fda3:d62e:1c20:1:78b8:3ff3:d604:f49f` | PC de Mateo (`/dev/ttyACM0`) | `lab4_sensors` → `lab6_secure` → `lab7_telemetry` → `lab8_golden`, todos con `ds18b20.overlay` |
| **C** (cliente) | `south` | ESP32-C6 **Super Mini** (la placa B del Lab 2, MAC `10:51:db:1b:f8:34`) | extaddr `82cf0afbbe91fbc9` · ML-EID `fde5:9930:380c:6952:8221:cad1:4184:95d1` · OMR `fda3:d62e:1c20:1:4097:32f4:5c8a:9e6a` | PC de Juan | Igual que S, **sin sensor** (temperatura simulada) |

**Red del Border Router (Labs 5–8):** `SoilSense-GFT`, PAN ID `0x5a17`, **canal 25**
(ADR-001), prefijo mesh-local `fde5:9930:380c:6952::/64`, prefijo **OMR
`fda3:d62e:1c20:1::/64`** y prefijo **NAT64 `fda3:d62e:1c20:2::/96`**. El dataset activo
quedó guardado en el Anexo E.

**Hotspot:** celular `vivo Y53s`, 2,4 GHz, canal Wi-Fi 6, WPA2-Personal, sin aislamiento
de clientes. Portátil de Mateo (flota de los Labs 7–8): `10.227.100.115` en `wlo1`.

**Dos versiones de Zephyr en el banco (hallazgo).** S se compiló en el PC de Mateo con
Zephyr `v4.4.0-13939-g2f0bc11264a8`, la versión fijada por el curso. C y el OTBR se
compilaron en el PC de Juan con **Zephyr `v4.5.0-rc3`**, como muestran sus arranques. Los dos
binarios del Lab 8 son el mismo código fuente (`lab8_golden` v1.0.0), pero **no el mismo
build**. Lo tratamos como una brecha de reproducibilidad del Golden Master en el ADR-008
y en la §9.

**Incidente de montaje (Lab 5).** El primer firmware de S lo compiló el PC de Juan **con
el overlay del DHT22** en lugar del DS18B20. `soilsense stats` lo delató (`sensor: dht22`,
`1193 failed (100.0 %)`). Se recompiló con `sensors/ds18b20.overlay` y desde entonces S lee
sin fallos (`102 in 204 s: 0 failed`).

## 2. Bitácora de laboratorio y resúmenes para stakeholders

### Lab 1: Caracterización RF

**Campañas de medición**

| Campaña | Lugar | Canal | TX | Uso en este DDR |
|---|---|---|---|---|
| Día 1 (2026-11-30) | Pasillo de la universidad, con obstáculos (muros, puertas, personas) | 20 | 0 dBm | Complementaria: escenario con obstáculos (solo datos de A; ver §6.5). |
| Día 2, serie 1 (2026-12-01) | Patio abierto sin obstáculos | 25 | 0 dBm | Anomalía documentada (§6.4). |
| Día 2, serie 2 (2026-12-01) | Patio abierto sin obstáculos | 25 | 0 dBm | **Oficial a 0 dBm** (§6.2). |
| Día 2 (2026-12-01) | Patio abierto sin obstáculos | 25 | 20 dBm | **Oficial a 20 dBm** (§6.3). |

Método de cada punto: A envía 100 pings de 64 bytes a B; **después** B envía 100 a A
(nunca simultáneos); luego ambos leen `ot neighbor table`. Antes de cada punto se
escribió un marcador `# <distancia>` en ambas consolas, así cada fila de las tablas se
puede rastrear hasta su línea en los logs.

---

#### Para Samuel (Arquitecto)

**Umbral de confiabilidad: RSSI promedio ≥ −78 dBm.** En las 31 mediciones direccionales
con RSSI ≥ −78 dBm la pérdida nunca pasó de 2 %, sin importar la distancia (de 1 a 80 m).
Entre −79 y −83 dBm está la zona gris: allí la pérdida va de 0 a 92 %, y en ese rango el
enlace es impredecible. Desde −85 dBm el enlace falla (20–73 %). La pérdida de 1–2 % que
aparece con señal fuerte no depende de la distancia: viene de interferencia y colisiones
(§5, Q2), y está dentro del intervalo de confianza de 1 % para 100 muestras.

**Alcance medido (patio abierto, canal 25):**
- **TX 0 dBm:** hay enlace hasta 40 m (30 m: 0 %/1 %; 40 m: 1 %/1 %), y a 50 m falla
  (92 %/43 %). Pero a 10 m y 25 m aparecen huecos de desvanecimiento con RSSI de −80 a −82 dBm
  y 3–7 % de pérdida. **A 0 dBm el margen sobre el umbral es casi nulo:** no sirve para producción.
- **TX 20 dBm:** pérdida ≤ 2 % y LQ 3 en todos los puntos hasta **80 m**, que era el límite
  del patio; el peor RSSI fue −72 dBm, es decir, ≥ 6 dB por encima del umbral. El alcance real es
  > 80 m.

**Espaciamiento recomendado: 20 m a TX 20 dBm** (rejilla cuadrada). Así se calculó:

| Término | Valor | Fuente |
|---|---|---|
| Umbral de confiabilidad | −78 dBm | Medido (§6) |
| Margen de desvanecimiento (≈ 2σ del ajuste) | +10 dB | σ = 4,9 dB (TX 20) |
| Margen de vegetación (cultivo entre nodos, antenas cerca del suelo) | +10 dB | **Supuesto**, falta validarlo en campo |
| RSSI objetivo de diseño | −58 dBm | Suma |
| Distancia a la que el modelo ajustado a TX 20 da −58 dBm | ≈ 21 m → **20 m** | RSSI = −31,5 − 20,1·log10(d) |

Con 30 m el margen total baja a ≈ 16 dB; puede funcionar con vegetación baja, pero no se
puede asegurar sin una prueba dentro del cultivo. **Riesgo para el Lab 2:** Thread admite
máximo 32 routers por partición. Una finca de 256 nodos tiene que ser en su mayoría de
end devices/REEDs, lo que afecta el diseño de la malla.

---

#### Para Gustavo (Producto)

10 ha = 100 000 m², lo que en un campo cuadrado da 316 m de lado. Nodos en rejilla cuadrada a $40 c/u:

| Espaciamiento | Nodos | Costo de hardware | Comentario |
|---|---|---|---|
| 40 m (TX 0, alcance bruto) | 64 | $2 560 | **No recomendado:** sin margen, ya falla en patio abierto. |
| 30 m (TX 20) | 121 | $4 840 | Margen ≈ 16 dB: posible, pero sin validar con cultivo. |
| **20 m (TX 20)** | **256** | **$10 240** | **Recomendado:** margen ≈ 20 dB (desvanecimiento + vegetación). |
| 10 m | 1 024 | $40 960 | Sobredimensionado. |

**Veredicto: PROBAR MÁS (test more).** El ESP32-C6 cumple con holgura en espacio
abierto (> 80 m a 20 dBm), así que no hay razón para cambiar de chip. Lo que más pesa en el
costo es la atenuación por vegetación, que todavía no medimos, y pasar de 20 m a 30 m reduce
el costo a menos de la mitad ($10 240 → $4 840). Recomendamos una prueba de un día dentro de un
cultivo real a 20, 30 y 40 m, a altura de nodo, antes de cerrar la lista de materiales. El
costo cubre solo el hardware del nodo; no incluye border router, gateway, batería ni instalación.

---

#### Para Edwin (Operaciones) — Tarjeta de campo

> **SoilSense · Red canal 25 · PAN 0x76a8 · TX 20 dBm**
>
> **A. "El nodo no se une"**
> 1. `ot state` → si dice `disabled`: el firmware arranca con la radio **apagada** después de
>    cada reinicio. Ejecutar `ot ifconfig up` y luego `ot thread start`.
> 2. Si dice `detached` por más de 2 min: comparar `ot channel` (debe ser **25**) y
>    `ot panid` (**0x76a8**) con el leader. Si no coinciden, volver a cargar el dataset activo del
>    leader (`ot dataset active -x` en el leader → `ot dataset set active <hex>` en el nodo).
> 3. `ot txpower` → **no se guarda al reiniciar**. Si no dice 20 dBm: `ot txpower 20`.
> 4. Confirmar que exista un leader encendido y a menos de 40 m sin obstáculos.
> 5. Es normal que el nodo pase por `child` antes de `router` (≈ 1–2 min) y que su RLOC16
>    cambie; para identificarlo se usa `ot eui64`, no el RLOC16 ni el extaddr.
>
> **B. "Se pierden datos de forma intermitente"**
> 1. `ot neighbor table` → mirar **Avg RSSI** y **LQ In**:
>    - RSSI ≥ −78 dBm y LQ 3: el enlace está bien, el problema no es la distancia (sigue al paso 3).
>    - RSSI entre −79 y −84 o LQ 2: **zona gris**. Subir el nodo, quitar obstáculos (personas,
>      máquinas, follaje) o mover el nodo 1–2 m: con mover poco se sale de un hueco de
>      desvanecimiento.
>    - RSSI ≤ −85: el enlace no es viable. Acercar un nodo o agregar un router intermedio.
> 2. Confirmar `ot txpower` = 20 dBm (se pierde al reiniciar).
> 3. `ot scan energy 500` (dos veces): si el canal 25 marca más de −90 dBm de forma repetida,
>    hay interferencia nueva. **No cambiar el canal de un solo nodo:** se cambia la red completa
>    (respaldo: canal 26, luego 15; ver ADR-001). Escalar a ingeniería.
> 4. Registrar la hora, el EUI-64, el RSSI y el resultado de `ot counters mac` para analizarlos después.

---

### Lab 2: Malla Thread — direcciones, saltos y autorrecuperación

**Montaje:** tres placas en un escritorio (A leader, B y C routers), canal 25, TX 0 dBm.
Como en un escritorio todas se oyen, el enlace A–C se degradó a propósito con
`ot macfilter rss add-lqi <extaddr> 1` en A y en C. Así B quedó como el único camino bueno.
Cada paso tiene su marcador `#` en los logs (`lab2/logs/`).

| Resultado | Valor | Evidencia |
|---|---|---|
| Malla de 3 routers | A leader; B y C routers, Link 1, LQ 3/3 | Router table de A, `lab2_A.log` l. 1138–1143 |
| RTT 1 salto A→B (20 pings, ML-EID) | 15 / **15,50** / 17 ms, 0 % | l. 1257 |
| RTT 2 saltos A→C por B | 30 / **30,25** / 32 ms, 0 % (repetición: 30,55 ms) | l. 1280 (y 1234) |
| **Costo del salto extra** | **≈ 14,8 ms** (30,25 − 15,50) | — |
| Tramas unicast de B mientras A hace 20 pings a C | **0** sin filtros → **40** con filtros (40/40 con ACK, 0 reintentos) | `lab2_B.log` l. 146 y 184 |
| Recuperación al desconectar B (3 corridas) | **9 s, 9 s, 9 s** (8 pings perdidos en cada caída) | §6.7 |

#### Para Edwin (Operaciones)

**La red se recupera sola en 9 s, y el objetivo era menos de 2 minutos.** En las tres
corridas desconectamos el router del medio (B) con tráfico en curso (1 ping por segundo de A
a C). En las tres se perdieron exactamente 8 pings seguidos, y en el segundo 9 el tráfico
volvió por el camino alterno. El RTT pasó de ≈ 31 ms (2 saltos por B) a ≈ 16 ms (1 salto
directo por el enlace débil A–C). Cuando B se reconectó, la ruta volvió a pasar por ella sin
intervención (≈ 1 min para que B fuera `router` otra vez).

**Condición importante:** la malla solo se cura si **ya existe** un camino alterno. En la
corrida invalidada (§6.7), C reingresó con el filtro puesto y el enlace directo A–C nunca se
formó (`Link 0`). En el campo eso equivale a un nodo que solo tiene un vecino.

> **Tarjeta de campo: "un nodo se apagó / no reporta"**
> 1. En el leader o en un router vecino: `ot router table`. Si la fila del nodo tiene **Age**
>    creciente (más de 60 s) o **LQ Out 0**, el nodo dejó de transmitir. Revisar alimentación,
>    cable o batería **en el sitio**.
> 2. Si el nodo enciende: `ot state`. Si dice `disabled`, ejecutar `ot ifconfig up` →
>    `ot thread start` → `ot txpower 20` (estos no se guardan al reiniciar). El LED pasa de
>    rojo a amarillo y luego a verde en ≈ 1 min.
> 3. **No identificar el nodo por su RLOC16:** cambia al reingresar (B pasó de `0xf000` a
>    `0xc000`). Usar el **EUI-64** o la **ML-EID**.
> 4. Revisar que los **vecinos** del nodo apagado sigan con al menos **otro router en la
>    tabla con Link 1**. Si alguno quedó con un solo vecino, está a un fallo de quedar aislado:
>    reportarlo a ingeniería para agregar un router.
> 5. Una pérdida breve (≈ 10 s de datos) cuando cae un router es normal: es el tiempo de
>    recuperación medido.

#### Para Samuel (Arquitecto)

- **Costo por salto: ≈ 15 ms de RTT por salto adicional** (15,5 ms con 1 salto y 30,3 ms con
  2), sin pérdidas y sin reintentos MAC. Una válvula a *h* saltos del gateway tiene un RTT de
  ≈ 15·*h* ms. Con 5 saltos son ≈ 75 ms, muy por debajo del presupuesto de 200 ms de CoAP
  (Lab 3). Además, cada router intermedio transmite 2 tramas por cada ida y vuelta que
  reenvía (contadores de B: 40 tramas por 20 pings), y eso consume energía **en los routers**.
- **Dirección que debe usar el firmware: la ML-EID.** Es la única unicast estable dentro de
  la malla: no depende de la topología. La **RLOC cambia** cuando un nodo cambia de rol o
  vuelve a la red, y lo medimos: B pasó de router ID 60 / `0xf000` a 48 / `0xc000`. La
  link-local solo sirve para el vecino directo, y el ALOC (`…fc00`) identifica el *servicio*
  de leader, no un nodo. Verificamos que la ML-EID de C no cambió después de reiniciarla
  (`fd0c:5cc0:af9c:3d80:bc6a:de2c:a131:7b39`).
- **Implicación de energía:** un router tiene el receptor siempre encendido. Con los
  **74 mA** de RX 802.15.4 del datasheet (Tabla 5-9), 2 pilas AA (≈ 2 500 mAh) durarían
  ≈ 34 h. Para la meta de 3 meses (≈ 2 160 h) se necesita un promedio de ≤ 1,2 mA. Por lo
  tanto **los routers deben tener alimentación permanente (red o solar) y los nodos a
  batería deben ser sleepy end devices** (Lab 3, ADR-004).

---

### Lab 3: CoAP — leer el sensor y comandar la válvula

**Montaje:** dos placas en un escritorio. C (leader) hace de gateway con el cliente CoAP de
OpenThread; S sirve los dos contratos de la API SoilSense (`/env/temp` y `/act/valve`,
[`docs/api.md`](../../docs/api.md)). Evidencia en `lab3/logs/` y los pantallazos del tablero
en `lab3/`.

| Resultado | Valor | Evidencia |
|---|---|---|
| GET `/env/temp`: tamaño de la solicitud / respuesta (CoAP) | **15 B / 17 B**, carga CBOR de 6 B | `lab3_S.log` l. 99 |
| RTT de GET (10, script `coap_client.py`) | **mediana 18 ms** (18–19 ms), 10/10 | `lab3_C.log` l. 139–150 |
| RTT de ping C→S (10 × 16 B) | 11 / **12,0** / 13 ms | `lab3_C.log` l. 122 |
| Observe durante 5 min | **30 notificaciones** (30 por umbral, 0 heartbeats) contra 300 GET de un sondeo a 1 Hz → **10× menos mensajes** | `lab3_S.log` l. 116–149 |
| PUT CON a una válvula fuera de la red | **≈ 82 s** hasta `ResponseTimeout` (el RFC 7252 predice 62–93 s) | `lab3_C.log` l. 266–273 |
| PUT NON a una válvula fuera de la red | C **no imprimió nada**: la orden se perdió en silencio | `lab3_C.log` l. 275 |
| Válvula dormida, poll de 5 s: RTT | 362 / **2 181** / 4 410 ms (objetivo < 5 s) | `lab3_C.log` l. 301 |
| PUT duplicados en la válvula dormida | **3 de 5** recibidos dos veces, sin efecto (idempotencia) | `lab3_S.log` l. 189–196 |

#### Para Daniela (agricultora)

**Las lecturas ahora llegan cuando cambian, no cuando alguien pregunta, y cuestan mucho
menos batería.** Con el prototipo Wi-Fi, el tablero tenía que preguntar todo el tiempo y
cada pregunta despertaba la radio del nodo. Ahora el tablero se "suscribe" una vez (CoAP
Observe) y el nodo avisa **solo cuando la temperatura se mueve más de 0,5 °C**, o cada 45 s
para decir "sigo vivo". En 5 minutos eso fueron **30 avisos en lugar de 300 preguntas**, y en
el tablero de prueba **263 consultas evitadas** (pantallazo `lab3/dashboard.png`). Cada aviso
es un paquete de radio de **19 bytes** con un dato de 6 bytes, contra cientos de bytes y
varios paquetes TCP por lectura en HTTP. La lectura le llega a usted unos 15–20 ms después de
que cambia.

Los nodos a batería **dormirán** y despertarán cada **5 s** a preguntar si tienen órdenes
(ADR-004). Con eso, 2 pilas AA duran del orden de **10 meses** según el datasheet (§6.10),
frente a los 4 días del prototipo Wi-Fi. A cambio, una orden de riego tarda **hasta 5 s** en
llegar a una válvula dormida (promedio medido: 2,2 s).

#### Para Edwin (Operaciones)

**Cómo se confirma una orden:** las órdenes de válvula van como **CON** (confirmables).
La válvula responde `2.04 Changed` con su estado real (`{"v": 1}` abierta / `{"v": 0}`
cerrada), y el gateway puede leerlo después con un GET (`2.05`). Si el gateway no recibe la
confirmación, **reintenta solo** (4 veces, con esperas que se duplican desde 2–3 s).

**Qué pasa si la válvula no responde:** después de **≈ 82 s** (medido) el gateway declara
`ResponseTimeout`. **Esa alerta es la señal para el técnico**: la orden *no* se confirmó y
alguien debe ir a revisar. Con una orden **NON** no hay alerta: se pierde en silencio. Por
eso **toda orden de válvula debe ser CON**; NON se usa solo para avisos de temperatura, donde
perder uno no importa porque llega otro.

**Latencia que debe esperar la cuadrilla:**

| Tipo de válvula | Tiempo hasta confirmar | Medido |
|---|---|---|
| Despierta (con alimentación) | ≈ 15–20 ms por salto | GET 18 ms, PUT inmediato |
| Dormida, poll de 5 s | **0,4 a 5 s** (≈ 2 s en promedio) | 362 / 2 181 / 4 410 ms |
| Fuera de la red | alerta a los **≈ 82 s** | `ResponseTimeout` |

**Repetir una orden es seguro:** si una orden se reenvía (por reintento o porque el técnico la
manda dos veces), la válvula responde `no change`. Lo vimos: con la válvula dormida, 3 de 5
órdenes llegaron dos veces y ninguna movió la válvula de más. Una orden con un valor inválido
(p. ej. `7`) se rechaza con `4.00 Bad Request` y la válvula no se mueve.

---

### Lab 4: Sensor real — ¿puedo confiar en la lectura?

**Montaje:** la temperatura simulada se reemplazó por una **sonda DS18B20 real** detrás del
mismo `/env/temp`. S la lee cada 2 s y aplica las verificaciones de plausibilidad. C observa
y hace GET como en el Lab 3. Evidencia en `lab4/logs/`, `lab4/ds18b20_ruido_soplido.png` y
los pantallazos del tablero en `lab4/`.

| Resultado | Valor | Evidencia |
|---|---|---|
| Sensor leído | 92 lecturas en 183 s, **0 fallidas**; tiempo de lectura **≈ 761 ms** | `lab4_S.log` l. 146–150 |
| Resolución | **0,0625 °C** (1/16 °C, 12 bits) | l. 153–183 |
| Ruido en 1 min sin tocar | **σ entre muestras seguidas = 0,034 °C** (±1 paso); deriva de 0,44 °C por enfriamiento | l. 153–183 |
| Soplido | **+3,06 °C** (24,75 → 27,81); mitad de la subida en **≈ 6 s**, mitad de la bajada en ≈ 12 s; **6 notificaciones** por umbral | l. 186–239 |
| Lecturas inyectadas | 90 → rechazada (rango); 31,5 → rechazada (salto +6,9 °C); **25,5 → aceptada** | l. 244–255 |
| Sensor perdido → C lo sabe | **60 s** después de la última lectura buena (5.03 "no fresh reading") | l. 258–269 |
| Nodo perdido → C lo sabe | **≈ 83 s** (`ResponseTimeout` de un GET CON); la observación queda en **silencio** | `lab4_C.log` l. 161–168 |
| Fallos de lectura, radio tranquila / ocupada | **0 % / 0 %** (64 y 75 lecturas; 1 200 pings a 10/s sin pérdidas) | `lab4_S.log` l. 316–332 |
| Offset contra la referencia | **No medido**: el equipo no tuvo acceso a un termómetro de referencia (sesión fuera del laboratorio). Exactitud asumida: ±0,5 °C del datasheet, **sin verificar** | — |

#### Para Edwin (Operaciones)

**Su cuadrilla puede distinguir un sensor muerto de un nodo muerto, porque fallan de forma
distinta:**

| Lo que ve el tablero / el gateway | Qué significa | Cuándo aparece | Qué hacer en campo |
|---|---|---|---|
| Aviso **"no fresh reading"** (respuesta **5.03**). El nodo **contesta**, pero dice que no tiene dato fresco | **Sensor muerto o desconectado; el nodo está vivo** | **60 s** después de la última lectura buena (medido 2 veces: 60,1 s y 60,9 s) | Revisar la sonda y su cable (el amarillo, de datos); no hace falta cambiar el nodo |
| **Silencio**: no llegan avisos ni heartbeats, y una consulta confirmable termina en `ResponseTimeout` | **Nodo caído o fuera de la red** (sin energía, sin radio, sin padre Thread) | Sin heartbeat a los **45 s**; `ResponseTimeout` a los **≈ 83 s** | Revisar alimentación y estado del nodo (`ot state`, LED); tarjeta del Lab 2 |

**Reglas para la cuadrilla:**
1. **El tablero ya no muestra un valor viejo como si fuera actual.** Antes del 5.03, las
   respuestas traen la **edad** del dato (Max-Age bajando: 47 → 31 → 10 s). Al minuto, el nodo
   deja de dar el valor y lo dice explícitamente. Esto corrige el caso del martes (24 °C toda la
   tarde con la sonda fuera de su base).
2. **Al reconectar la sonda, el nodo se recupera solo** en la primera lectura (`Sensor back`), pero
   **los suscriptores deben volver a registrarse**. El tablero de Daniela lo hace solo (≈ 30 s
   después); un cliente manual no.
3. **Después de reiniciar un nodo** (botón o corte de energía), el nodo conserva la red, pero **la
   radio arranca apagada**: hay que encenderla (`ot ifconfig up`, `ot thread start`). Además, **la
   suscripción del gateway se pierde** y hay que registrarla de nuevo. Los primeros dos GET
   después del reinicio pueden fallar mientras el gateway vuelve a encontrar al nodo.
4. Un valor **creíble pero falso** (por ejemplo 25,5 °C cuando el aire está a 24,5 °C) **pasa los
   filtros del nodo**. Si una lectura no cuadra con la de nodos vecinos, repórtela: solo la
   comparación entre sensores o la autenticación (Lab 6) la detectan.

---

### Lab 5: Border Router — la malla sale a Internet

**Montaje:** OTBR de dos placas: la ESP32-S3-N16R8 (host, Wi-Fi) maneja por UART (Spinel,
GPIO5→4 y GPIO4→5 cruzados, más GND) la radio de un ESP32-C6 con `lab5_rcp`. La S3 se unió
al hotspot del celular y formó la red `SoilSense-GFT` en el canal 25. S y C pasaron a esa red
con `ot dataset set active` (firmware `lab4_sensors`, que ya trae SLAAC). Evidencia en
`lab5/` y en el Anexo E.

| Resultado | Valor | Evidencia |
|---|---|---|
| La S3 habla con el RCP (Tarea A) | `ot rcp version` → `OPENTHREAD/4a8d33459; Zephyr; Dec 15 2026 09:55:38`; `ot version` → `OPENTHREAD/4a8d33459; Zephyr; Dec 15 2026 10:16:58`; arranque con `Found 8MB PSRAM device` | Consola de la S3 (bitácora de Juan) |
| Wi-Fi y border routing (Tarea B) | `wifi status`: COMPLETED, 2,4 GHz, canal 6, WPA2-PSK, RSSI −34 a −45 dBm. `ot state` = **leader**, `ot br state` = **running**, NAT64 `PrefixManager: Active`, `Translator: Active` | Consola de la S3; `lab5/02_lab5_hotspot_vivo_y53s_24ghz.jpg` |
| Prefijo que anuncia el OTBR | **OMR `fda3:d62e:1c20:1::/64`**, flags **`paros`**, preferencia `low`, publicado por `d400` (el OTBR). Es una **ULA** (`fd…`): el hotspot no delega un prefijo global (sin DHCPv6-PD), así que el OTBR genera uno propio | `ot br omrprefix`, `ot netdata show` |
| Sin Wi-Fi no hay prefijo | Antes de conectar la S3 al hotspot, `ot netdata show` en S tenía `Prefixes:` y `Routes:` **vacíos** y S solo tenía 3 direcciones. El border routing arranca solo cuando hay enlace de subida | Consola de S, 14:15 |
| S y C en la red del OTBR (Tarea C) | Router table del OTBR: **OTBR** ID 53 `0xd400` (leader), **S** ID 51 `0xcc00`, **C** ID 48 `0xc000`, todos con LQ 3/3. Child table vacía: los tres son routers | `ot router table`, `ot child table` (S3) |
| La dirección nueva de S | **OMR `fda3:d62e:1c20:1:78b8:3ff3:d604:f49f`**, por SLAAC sobre el prefijo que el leader distribuyó en el Network Data | `ot ipaddr` de S (anotado en §4) |
| RTT dentro de la malla, C → S (16 B × 10) | **13,3 ms** promedio (12 / 19 ms), 0 % de pérdida. El Lab 3 midió 12,0 ms | Consola de C (bitácora de Juan) |
| Ruta del portátil hacia la malla (Tarea D) | `fda3:d62e:1c20:1::/64 via fe80::d605:92ff:fe7b:3028 dev wlo1 proto ra metric 600`: la instaló el **kernel del portátil** a partir del **Route Information Option (RFC 4191)** que el OTBR anuncia en sus RA por Wi-Fi | `ip -6 route` del portátil |
| Wi-Fi, portátil → OTBR, ahorro **activado** | **291,8 ms** promedio (54,2 / 1 051,9 ms, σ 223,7 ms) y **5 respuestas duplicadas** | `ping -c 10 10.227.100.62`, 15:42 |
| Wi-Fi, portátil → OTBR, ahorro **desactivado** | **9,00 ms** promedio (6,10 / 15,9 ms, σ 2,8 ms; mediana 8,2 ms), 0 %. Una serie anterior, a las 14:31, dio 7,69 ms (4,74 / 9,89 ms) | `lab5_laptop.log` (15:43) |
| Portátil → S, `ping -6` | **115,6 ms** promedio (32,9 / 438,8 ms); **mediana 38 ms**: 7 de 10 entre 33 y 39 ms y 3 ráfagas de 171, 262 y 439 ms. (A las 15:33, antes de apagar el ahorro: 214 ms de promedio, 34–1 053 ms) | `lab5_laptop.log` |
| Portátil → S, 10 GET CoAP `/env/temp` | **33 ms** de mediana (32 / 36 ms), **10/10 `2.05`**, `{'t': 26.5625}` `a16174f94ea4`. Repetición a las 15:54: 46 ms de mediana (32 / 444 ms) | `lab5_laptop.log`; S registra los GET (`lab5_S.log`, 00:11:34) |
| Tablero en el celular | `http://10.227.100.115:5000` en el celular: "Connected. Receiving CoAP Observe notifications", CBOR `a16174f94ea4` (6 B), **Open → `Valve: open`**. **Línea de S para ese PUT:** `PUT /act/valve from fd7e:e766:9e:7423:5138:2943:9889:8e73 (CON): OPEN -> 2.04, CoAP 13 B, request 23 B` (00:12:01); después, 5 PUT más alternando CLOSED/OPEN | Foto `lab5/04_…jpg` (15:36); `lab5_S.log` l. 98–103 |
| NAT64, S → 8.8.8.8 (`ot ping 8.8.8.8 16 10`, Tarea E) | `Pinging synthesized IPv6 address: fda3:d62e:1c20:2:0:0:808:808` = prefijo NAT64 `/96` + `8.8.8.8` (`0808:0808`). **78,5 ms** promedio (54 / 106 ms), 10/10, `hlim=115` | `lab5_S.log` l. 107–119; ruta `fda3:d62e:1c20:2::/96 sn low d400` en `ot netdata show` |
| OTBR apagado (Tarea F) | **C → S `PUT /act/valve 1` por mesh-local: `2.04`**, `a1617601`. S lo registra: `PUT /act/valve from fde5:9930:380c:6952:8221:cad1:4184:95d1 (CON): OPEN -> 2.04, request 18 B` (00:15:12.758). El GET del portátil **falla**: no hay ruta hacia la malla | `lab5_S.log` l. 122; consola de C (bitácora de Juan) |
| OTBR de vuelta | Con `autostart.conf` la S3 se reconecta sola al Wi-Fi y a Thread: vuelve como **leader** con `br state` = running, sin volver a pegar el dataset (solo hay que repetir `wifi ps off`) | Consola de la S3 |

| Tablero en el celular (Tarea D, 15:36) | Hotspot en 2,4 GHz (Tarea B) |
|---|---|
| <img src="lab5/04_lab5_dashboard_coap_telefono_ok.jpg" width="260"> | <img src="lab5/02_lab5_hotspot_vivo_y53s_24ghz.jpg" width="260"> |

**Tres incidentes que dejaron lección:**
1. **`4.04 Not Found` en todos los GET.** En S había quedado activo `ot coap start`. Ese
   servidor CoAP de la consola de OpenThread ocupa el puerto UDP 5683 y no tiene recursos,
   así que respondía `4.04` a todo. Con `ot coap stop`, el firmware volvió a atender
   (`2.04` al PUT) (`lab5/03_lab5_diagnostico_404_ot_coap_conflict.jpg`). **Regla:**
   `ot coap start` solo en el cliente, nunca en el servidor.
2. **El primer firmware de S traía el overlay del DHT22** (§1): 100 % de lecturas
   fallidas. Se recompiló con el del DS18B20.
3. **S se separó de la red a las 15:55.** Un GET del portátil terminó en
   `ConRetransmitsExceeded`, y el log de S muestra por qué: `Thread role: leader` a las
   00:25:36 (`lab5_S.log` l. 134). S formó una partición propia y quedó fuera del alcance
   del OTBR. Se recuperó al reiniciarla con el firmware del Lab 6.

**Limitaciones de las medidas (declaradas):**
- La serie con el ahorro **activado** (291,8 ms, 15:42) se tomó fuera de `script` y está
  transcrita de la terminal. Las demás están en `lab5_laptop.log`.
- La serie portátil → S de las 15:54 se tomó **con el ahorro ya apagado** (el ping al OTBR
  de las 15:43 dio 9 ms), pero tiene tres ráfagas de 171–439 ms, del mismo tipo que las del
  OTBR con el ahorro encendido. Su promedio (115,6 ms) queda dominado por esas tres
  muestras, así que en §6 la latencia que agrega el OTBR se calcula **con medianas y con
  promedios**, y se declaran las dos.
- Los PUT del celular llegan a S con la dirección del **portátil**
  (`fd7e:e766:9e:7423:…`, una ULA que el OTBR anuncia en el Wi-Fi), porque el tablero es un
  proxy: el celular habla HTTP con el portátil y el portátil habla CoAP con S. El valor
  `a16174f94ea4` de la foto y el de los GET de S (00:11:34) es el mismo.
- El error exacto del GET del portátil con el OTBR apagado **no quedó capturado**: esa
  terminal no tenía activo el entorno de Python (`No module named 'aiocoap'`).

#### Para Daniela (agricultora)

**Sí: desde su celular ya puede ver el campo y abrir la válvula**, siempre que el celular
esté en la red Wi-Fi de la finca (por ahora, el hotspot). Lo probamos: el tablero mostró la
temperatura real del suelo y el botón **Abrir** abrió la válvula (foto de su pantalla en
`lab5/`).

- **¿Qué tan rápido?** Una lectura tarda **≈ 33 ms** desde el portátil (mediana de 10; 46 ms
  en una repetición). En el celular la respuesta es instantánea a simple vista. Si el Wi-Fi de la caja nueva está
  en ahorro de energía, la espera sube a **≈ 0,3 s** y a veces a 1 s, y por eso lo dejamos
  apagado.
- **¿Y si la caja nueva (el Border Router) se daña?** Lo probamos desenchufándola:
  - **su celular deja de ver el campo**, porque la caja es la única puerta entre el Wi-Fi y
    la malla;
  - **la válvula sigue obedeciendo** a quien esté en el campo: una orden desde otro nodo de
    la malla se cumplió (`2.04`) con la caja apagada. La malla no depende de la caja para
    funcionar, solo para salir de ella.
- **Al volver la luz**, la caja se reconecta sola al Wi-Fi y a la malla, sin que nadie
  tenga que configurarla.
- **Ojo (lo arregla el Lab 6):** hoy cualquier persona conectada al mismo Wi-Fi podría leer
  la temperatura y abrir la válvula. No comparta la clave del hotspot hasta el próximo lab.

---

### Lab 6: CoAPS — un candado en los bytes

**Montaje:** la misma red del Lab 5. S y C con `lab6_secure`: el servidor CoAP pasa a
**DTLS 1.2 en UDP 5684**, con `TLS_PSK_WITH_AES_128_CCM_8`, identidad `soilsense-pilot` y la
clave del equipo. La clave es `-DCONFIG_LAB_PSK` en la línea de compilación (en el Lab 8 pasa a
`secrets.conf`). El puerto 5683 queda cerrado. Evidencia en `lab6/` y en el Anexo F.

**Tarea A (STRIDE, escrita a las 16:15 del 15-dic, antes de la Tarea B):** ver la tabla
STRIDE en el ADR-006 (§3).

| Prueba (Tarea B) | Resultado | Evidencia |
|---|---|---|
| CoAP sin cifrar, portátil → S | **Rechazado**: `Network error: NetworkError` (el 5683 está cerrado) | `lab6_laptop.log` |
| CoAP sin cifrar, C → S (`ot coap get`) | **Rechazado**: `ResponseTimeout` | Consola de C (bitácora de Juan) |
| CoAPS con la clave del equipo, C → S | **Servido**: 3 GET `2.05` (28,75 °C), PUT `OPEN -> 2.04`, `request 25 B` | `lab6/logs/lab6_S_consola.txt` l. 135–138 (S registra la ML-EID de C) |
| CoAPS con la clave del equipo, portátil → S | **Servido**: handshake de **164 ms** y 10/10 `2.05`, `{'t': 27.8125}` | `lab6_laptop.log`; `lab6_S_consola.txt` l. 140–148 |
| CoAPS con una clave incorrecta, portátil → S | **Rechazado en silencio**: `DTLS: handshake timed out after 10 s`. **S no imprime nada** | `lab6_laptop.log`; ninguna línea en S |
| CoAPS con una clave incorrecta, C → S | **Rechazado**: `10 002 ms (-116)` | Consola de C (bitácora de Juan) |

| Costo del candado (Tareas C y D) | Valor | Evidencia |
|---|---|---|
| Handshake **dentro de la malla**, C → S | **100 ms**; GET en la sesión de 22–23 ms; PUT de 23 ms | Consola de C; la separación de 23 ms entre los 3 GET de C en S (`.939 → .962 → .985`) lo confirma |
| Handshake **a través del OTBR**, portátil → S | **164 / 165 ms** (590 ms en un intento con Wi-Fi lento; 201 ms del tablero) | `lab6_laptop.log` |
| Vuelos del handshake (`-v`) | **6 vuelos = 3 idas y vueltas de ≈ 55 ms**: ClientHello → HelloVerifyRequest (cookie de 32 B) → ClientHello + cookie → ServerHello + ServerHelloDone → ClientKeyExchange + ChangeCipherSpec + Finished → ChangeCipherSpec + Finished | `lab6_laptop.log` |
| GET en una sesión abierta, portátil → S | **36 ms** de mediana (35 / 39 ms, 10/10). En el Lab 5, sin cifrar: 33 ms (y 46 ms en una serie con ráfagas del Wi-Fi). El cifrado no agrega una diferencia medible | `lab6_laptop.log` |
| Captura del cable | 9 paquetes UDP/5684: 6 del handshake (**67 → 60 → 99 → 120 → 109 → 67 B**), GET cifrado de **46 B**, respuesta de **48 B** y alerta de cierre de **31 B**. **`a1 61 74` no aparece en ningún byte** (búsqueda binaria: `False`) | `lab6.pcap`; `lab6/wireshark_appdata.png` |
| Bytes que agrega DTLS por mensaje | **29 B** = 13 (encabezado del registro) + 8 (nonce explícito) + 8 (etiqueta CCM-8). GET: 17 + 29 = 46; respuesta: 19 + 29 = 48; alerta: 2 + 29 = 31 | Wireshark: `Length: 33` = 8 + 17 + 8 |
| Clientes a la vez (Tarea F, opcional) | **4 sesiones** (`CONFIG_NET_SOCKETS_TLS_MAX_SESSION_CONTEXTS=4`): las sesiones 1–3 abrieron (783 / 671 / 173 ms) y la 4.ª y la 5.ª agotaron el tiempo a los 8 s. El cuarto lugar lo ocupaba la sesión abandonada del tablero, que expira a los 120 s | `lab6_laptop.log` |
| Tablero cifrado (Tarea E) | `[CoAPS] Session up, handshake 201 ms`; 5 PUT `2.04` registrados en S (`OPEN`/`CLOSED`, 00:17:28 → 00:18:53, `request 25 B`) | `lab6_laptop.log`; `lab6_S_consola.txt` l. 151–159 |

![Wireshark: registro Application Data desplegado](lab6/wireshark_appdata.png)

**Pendiente de evidencia:** la captura de pantalla del celular con el tablero cifrado (Tarea
E). Los PUT de S llegan desde la dirección del portátil porque el tablero es un proxy, así
que el log por sí solo no prueba que el clic vino del celular.

**Nota de reproducibilidad:** en la Tarea F se escribió por error la ruta `/env/tempmp`. La
prueba solo cuenta handshakes, así que el resultado (4 lugares) no cambia.

#### Para Edward (Seguridad)

**El atacante del Wi-Fi de invitados ya no puede leer la temperatura ni falsificar una
apertura de la válvula.** Lo comprobamos atacando nosotros mismos:

- **Leer o mandar sin la clave:** el CoAP normal (puerto 5683) ya no existe en los nodos; la
  petición no recibe respuesta (portátil y C).
- **Con una clave adivinada:** el nodo no responde nada y el atacante solo ve que se le agota
  el tiempo (10 s). El nodo ni siquiera registra la petición, así que no gasta trabajo en ella.
- **Con la clave del equipo:** las lecturas y las órdenes a la válvula funcionan desde la
  malla y desde el portátil a través del Border Router.
- **Lo que vería en el aire:** capturamos el Wi-Fi durante una lectura y **la lectura no
  aparece en ningún byte**. Solo se ve que hubo 2 mensajes de 46 y 48 B al puerto 5684.

**Lo que cuesta el candado:**
- **Abrir la sesión** toma 3 idas y vueltas: **100 ms** dentro de la malla y **≈ 165 ms**
  desde el portátil, 18 veces por debajo de la meta de 3 s.
- **Cada mensaje** carga **29 B** extra, que todavía caben en una trama de radio.
- **Con la sesión abierta**, una lectura tarda lo mismo que sin cifrar (**36 ms**).
- **Regla de operación:** abrir la sesión una vez y mantenerla. Un handshake por lectura
  multiplicaría el costo por ~4 (§6).

**Lo que todavía no cubre:**
- **La clave es una sola para toda la finca:** quien la saque de un nodo robado puede
  hablarle a todos, y no se puede revocar un solo nodo (ADR-006).
- **Un nodo solo atiende a 4 clientes a la vez**, así que alguien con la clave puede ocupar
  los cupos (fila DoS del STRIDE).
- **La consola USB de cada placa sigue sin contraseña.**

---

### Lab 7: La flota se reporta sola

**Montaje:** S (`north`) y C (`south`) con `lab7_telemetry` y la clave del equipo. Al Lab 6
se le suma el recurso **`/sys/health`**: batería (simulada), RSSI del enlace, uptime y
handshakes DTLS fallidos, en CBOR y observable. En el portátil de Mateo corre la flota en
Docker (**Mosquitto :1883, InfluxDB :8086, Telegraf, Grafana :3000**) y el **puente
`coap_mqtt_bridge.py`**: una sesión DTLS por nodo, que observa `/env/temp` y
`/sys/health` y republica en JSON en `soilsense/<nodo>/env` y `soilsense/<nodo>/health`.
Evidencia en `lab7/` y en el Anexo G.

| Resultado | Valor | Evidencia |
|---|---|---|
| `health` en la consola de S | `batt: 3299 mV (simulated)`, `rssi: -41 dBm`, `up: 62 s`, `hsfail: 0`, `period: 60 s` | `lab7_S.log` |
| `GET /sys/health` por CoAPS, decodificado | `{'batt': 3294, 'rssi': -41, 'up': 375, 'hsfail': 0}`. **Payload CBOR de 30 B**: `a4` (mapa de 4) · `64 "batt" 19 0cde` (3294) · `64 "rssi" 38 28` (−1 − 40 = −41) · `62 "up" 19 0177` (375) · `66 "hsfail" 00` (0). Otro GET a las 17:5x: `{'batt': 3264, 'rssi': -40, 'up': 2194, 'hsfail': 4}`, handshake de 190 ms, RTT de 41 ms | El primero, transcrito de la terminal (handshake de 1 485 ms, RTT de 43 ms); el segundo, `lab7/logs/lab7_laptop.log` |
| Tamaño de la notificación | **≈ 43 B de CoAP** = 30 B de CBOR + ≈ 13 B de encabezado, token y opciones (la misma diferencia que se mide en el Lab 8: 39 B de CBOR → 52 B de CoAP). Las líneas `notify /sys/health (CON): CoAP n B` están en `lab7_S.log` | `lab7_S.log`; `lab8/logs/lab8_S_consola_e2e.txt` l. 66 |
| Periodo de reporte | **60 s** (`period: 60 s`, ADR-007) | `health` en S y C |
| El broker, en JSON | `soilsense/north/health {"batt": 3287, "rssi": -40, "up": 781, "hsfail": 0}` y lo mismo para `south` (`{"batt": 3270, "rssi": -32, …}`); `soilsense/north/env {"t": 24.125}` | `mosquitto_sub -t 'soilsense/#' -v` (Anexo G) |
| Tablero Grafana | **2 de 2 nodos** en verde en el portátil y en el celular (`http://10.227.100.115:3000`), con 0 handshakes fallidos | `lab7/05`, `06`, `07`, `grafana_primera_vista.png` |

**Simulacros (Tarea D).**

| Simulacro | Acción | Lo que mostró el tablero | Tiempo de la acción al rojo | Evidencia |
|---|---|---|---|---|
| 1. Nodo en silencio | Juan desconectó la alimentación de C (`south`) | `south` en **rojo** ("Seconds since the last report" > 150 s) mientras `north` siguió en verde (23 s) | **No cronometrado** (no se anotó la hora de la desconexión). Por diseño: 150 s de umbral + ≤ 10 s de refresco = **≤ 160 s < 3 min** | `lab7/08`, `09` (17:39) |
| 2. Batería baja | `health batt 2900` en C | `south` cae a **2 895 mV en rojo** (< 3 000 mV); `north` sigue en 3 266 mV | **No cronometrado**. Por diseño: ≤ 60 s (próximo reporte) + ≤ 10 s | `lab7/11`, `12`, `16` |
| 3. Clave incorrecta | `coap_client.py --psk wrong` contra `north` a las **17:58:49** | `hsfail` de `north`: **8 → 12** en el reporte de las **18:00:00** | **71 s** (+ ≤ 10 s de refresco de Grafana) | `lab7_drills.log`; `lab7/13`, `14`, `grafana_hsfail_y_bateria_rojo.png` |
| 4. Reinicio | RST en C (`south`) | El uptime de `south` cae de 30 a **11 min** | **No cronometrado**. Medido en el Lab 8 con el mismo puente: **97–135 s** hasta volver a reportar | `lab7/12`, `15` |

| Flota en verde (portátil) | Nodo callado: south en rojo | Batería baja: 2 895 mV | `hsfail` = 8 en rojo | Puente detenido: todos en rojo |
|---|---|---|---|---|
| <img src="lab7/grafana_primera_vista.png" width="220"> | <img src="lab7/08_lab7_drill1_nodo_silencioso_rojo_4min.jpg" width="150"> | <img src="lab7/11_lab7_drill2_bateria_baja_2895mv_rojo.jpg" width="150"> | <img src="lab7/14_lab7_drill3_hsfail_rojo_north_8.jpg" width="150"> | <img src="lab7/10_lab7_diagnostico_bridge_caido_ambos_rojos.jpg" width="150"> |

**Lo que aprendimos de los simulacros:**
1. **Una sonda con clave incorrecta suma 4 al contador, no 1.** El cliente reenvía su
   ClientHello durante los 10 s que espera, y S cuenta cada intento (4 → 8 → 12; el Lab 8
   lo confirma con `DTLS handshake failed … 1, 2, 3, 4 so far`).
2. **Si se apagan todos a la vez, el problema no está en los nodos.** A las 17:41 se detuvo
   el puente (`pkill`) y a las 17:47 **los dos** nodos estaban en rojo, congelados en su
   último valor (`lab7/10`). Un solo nodo en rojo es un problema de ese nodo o de su enlace;
   todos en rojo, del puente, del broker o del Border Router.
3. **Incidente: se agotó la tabla de observadores de S.** Cada nodo admite **4 observadores**
   (`CONFIG_COAP_SERVICE_OBSERVERS=4`) y cada puente ocupa 2. Hubo dos o tres puentes
   corriendo a la vez y, al matarlos, sus observaciones **quedaron registradas en S**. El
   puente nuevo ya no conseguía observar y entró en un bucle de reconexión cada ≈ 1 s
   (`[north] no notification for 150 s: registering again`, 75 veces en ≈ 1 min,
   `lab7/bridge_incidente_observers.txt`). Se resolvió con un solo puente cuando las
   observaciones viejas expiraron. Es una **denegación de servicio sobre la visibilidad**
   que no necesita la clave: basta con abrir observaciones y abandonarlas (§9).
4. **Una vez la ruta RA no llegó al portátil**: `Network is unreachable`, aunque el
   portátil seguía en el hotspot. Se agregó a mano con
   `ip -6 route add fda3:d62e:1c20:1::/64 via fe80::d605:92ff:fe7b:3028 dev wlo1`.

**Tarea E (opcional, broker en la nube con TLS): no realizada.**

#### Para Gustavo (producto)

**Sí: la salud de toda la flota cabe en una sola pantalla.** Grafana muestra por nodo:
- cuánto hace que reportó (verde < 150 s);
- su batería (rojo < 3 000 mV);
- la calidad de su enlace (RSSI);
- los intentos de acceso con una clave incorrecta;
- cuánto lleva encendido.

Lo vimos en el portátil y en un celular, y las cuatro fallas provocadas se vieron en rojo.

**El camino de una lectura, salto por salto:**
1. La **sonda DS18B20** entrega la temperatura al ESP32-C6 por 1-Wire.
2. El **nodo** la codifica en CBOR (6 B), la cifra con DTLS y la envía como notificación
   **CoAP Observe**, dentro de un paquete IPv6 comprimido con 6LoWPAN, por la **malla
   Thread** (802.15.4, canal 25).
3. El **Border Router** (radio C6 + ESP32-S3) la pasa al **Wi-Fi** sin abrirla: solo enruta.
4. El **puente** en el portátil descifra la sesión DTLS, decodifica el CBOR y lo vuelve a
   publicar como **JSON en MQTT** (`soilsense/north/env`).
5. El **broker Mosquitto** la reparte a quien esté suscrito.
6. **Telegraf** la guarda en **InfluxDB**.
7. **Grafana** la consulta y la dibuja en su pantalla.

**Costo y riesgo:**
- Los reportes de salud cuestan unos **13 s de radio al día por nodo** (ADR-007), es decir,
  nada frente a la batería.
- **El puente es un punto único de falla para ver la finca, pero no para regarla:** si se
  cae, el tablero se pone todo en rojo, pero las válvulas siguen obedeciendo dentro de la
  malla.

---

### Lab 8: El Golden Master — sobrevivir al guion del caos

**Montaje:** S (`north`) y C (`south`) con **`lab8_golden` v1.0.0**: el nodo del Lab 7 más
1. la clave en `secrets.conf`, que git ignora;
2. la versión dentro de `/sys/health`;
3. la reunión automática a la red al arrancar;
4. un límite de **8 peticiones por cliente cada 10 s** (`4.29`);
5. la **válvula a prueba de fallos** (se cierra sola a los 30 s sin vecinos);
6. un **watchdog** de 10 s.

El OTBR se recompiló con `autostart.conf` (Wi-Fi y dataset guardados en flash). Evidencia en
`lab8/` y en el Anexo H.

| Resultado | Valor | Evidencia |
|---|---|---|
| Arranque del Golden Master (Tarea A) | `SoilSense Golden Master v1.0.0` → `Watchdog armed: 10 s, hardware fallback on` → `Rejoining the stored Thread network` → `child` a los **2,5 s** → `router` a los **89,6 s**, **sin escribir ningún comando** | `lab8/logs/lab8_S_consola_e2e.txt` l. 46–53 (S); arranque de C con la misma línea |
| Versión en la telemetría | `/sys/health` = `{…, 'ver': '1.0.0'}`: 39 B de CBOR, **52–55 B de CoAP** | `lab8_S_consola_e2e.txt` l. 66, 72; `lab8_e2e.log` |
| La clave fuera de git | `git check-ignore -v` → `.gitignore:28:firmware/*/secrets.conf`; `git grep -n '<clave>'` → **sin resultados** | Terminal del portátil, 18:4x |
| Suite de punta a punta (Tarea D) | **10 passed, 0 failed**: 5683 rechazado · clave incorrecta rechazada · handshake de 198 ms · contrato de `/env/temp` · contrato de `/sys/health` · ida y vuelta de la válvula en **103 ms** · `4.04` · `4.00` · estrés **20/20, 167 ms** de promedio (35 / 1 766 ms) · **primer `4.29` en la petición 9** | `lab8/logs/lab8_e2e_y_bridge.txt` |
| El límite de tasa en el nodo (Tarea B) | 8 GET atendidos entre 00:09:42.031 y 00:09:43.419; del 9.º en adelante, `<wrn> rate_limit: 4.29 to … over 8 requests in 10 s, retry in 9 s` (×4) | `lab8_S_consola_e2e.txt` l. 94–105 |
| Válvula a prueba de fallos (Tarea B) | C abre la válvula de S (`PUT … OPEN -> 2.04`, 00:19:43.578); se niegan los 2 vecinos de S con `ot macfilter addr denylist` (entre 00:21:38 y 00:22:23); **`Thread role: leader` a las 00:24:24.236**; **`FAILSAFE: no neighbour for 30 s with the valve open: closing it` a las 00:24:54.861** | Consola de S (Anexo H) |
| Pentest: clave de red Thread falsa | C con `networkkey 00112233…eeff`: queda como **leader de una partición propia**, `ot partitionid` **685116508** contra **1229917245** de la red, `ot neighbor table` vacía | Consola de C (bitácora de Juan); `partitionid` de S verificado |
| Pentest: clave DTLS falsa con el tablero abierto | `hsfail` sube **0 → 4** en el reporte siguiente y se pone en rojo | `lab8_S_consola_e2e.txt` l. 67–70; `lab8_drills.log` |

**Qué falla responde cada mecanismo del Golden Master (Tarea A, leído en `firmware/lab8_golden/src`):**

| Mecanismo (archivo) | Falla que responde | Visto en el banco |
|---|---|---|
| Clave en `secrets.conf` + `CONFIG_LAB_PSK` sin valor por defecto (`Kconfig`) | La clave publicada en git o en un binario de ejemplo (en el Lab 6 el Kconfig traía un valor por defecto) | `git check-ignore`, `git grep` vacío |
| Versión (`VERSION` 1.0.0, `ver` en `/sys/health`) | No saber qué binario corre en cada nodo del campo | `'ver': '1.0.0'` en Grafana y en la suite |
| Reunión automática a la red (`thread_autostart`) | Un nodo que, tras un corte de luz, queda con la radio apagada hasta que alguien escriba `ot thread start` (el `MANUAL_START` de los Labs 1–7) | `Rejoining the stored Thread network` → `router` sin comandos |
| Límite de tasa por cliente (`rate_limit.c`) | Un cliente (o atacante con la clave) que satura el nodo con peticiones y agota CPU, radio y batería | `4.29` desde la petición 9 |
| Válvula a prueba de fallos (`valve.c`) | Una válvula abierta en un nodo aislado que nunca recibe el "cierra" (la falla grave del Lab 3) | `FAILSAFE … closing it` |
| Watchdog de tareas con respaldo por hardware (`watchdog.c`) | Firmware colgado (bloqueo de la cola de trabajo o del hilo de lectura) que deja el nodo vivo pero mudo | `health stall` → `rst:0xc (SW_CPU)` |

**Simulacros del caos (Tarea C), mirando solo el tablero y los logs:**

| # | Simulacro | Qué se hizo | Resultado | Meta |
|---|---|---|---|---|
| 1 | Arranque en frío | **No realizado** en el orden del SOP (todo apagado; el OTBR al final) | El dato más cercano: S, al encender con el Golden Master por primera vez, fue `child` a los 2,5 s y `router` a los 89,6 s, sin intervención | < 120 s |
| 2 | Apagón del OTBR | S3 desenchufada de **19:13:55 a 19:17:10** (3 min 15 s; el SOP pide 10 min) | Durante el apagón, **C → S por ML-EID: GET en 22 ms, PUT 1/0 `2.04` en 23 ms** (la malla siguió sola). Al volver la S3: `north` reportó a las **19:17:41 (31 s)** y `south` a las **19:17:50 (40 s)** | < 120 s ✅ |
| 3 | Pérdida del padre | La prueba de la válvula a prueba de fallos dejó a S **sin ningún vecino**. En el apagón, S perdió a su mejor router (el OTBR, −38 dBm) y siguió alcanzable por C (−66 dBm) | Sin vecinos: `leader` + `FAILSAFE` 30,6 s después (arriba). Con un vecino: re-enrutó sola | Válvula cerrada < 180 s (ver abajo) |
| 4 | Inundación | `test_e2e.py` (estrés + ráfaga) con el puente corriendo | **0 reinicios**: el uptime de los dos nodos siguió creciendo (north 29 min, south 42 min a las 18:55), con reportes cada 60 s sin cortes entre 18:51 y 19:03 | Sin caídas ✅ |
| 5 | Reinicios + un firmware colgado | RST en north (≈ 19:03:07); en south, RST y luego **`health stall`** | south: `Stalling the system workqueue` → **`rst:0xc (SW_CPU)`** a los 10 s → `v1.0.0` y de vuelta en la red sola. **Vuelta al tablero: south ≈ 97 s ✅, north ≈ 135 s ⚠️** | < 120 s |
| 6 | Prueba nocturna (soak) | **No realizada** (12 h) | Observado: **≈ 0,8 h sin reinicios no planeados** (north de 18:25:39 a 19:03, south de ≈ 18:13 a 19:03) | ≥ 12 h / 0 |

| Inundación: 0 reinicios (18:55) | Huella del aislamiento en el RSSI de north (18:51) |
|---|---|
| <img src="lab8/18_lab8_drill4_flood_uptime_0_reboots.jpg" width="220"> | <img src="lab8/20_lab8_drill3_failsafe_huella_rssi_north.jpg" width="220"> |

**Hallazgos que cambian el diseño:**
1. **El nodo vuelve en segundos; el tablero, en minutos.** Tras un RST, north volvió a la
   red en 2,6 s, pero al tablero llegó **≈ 135 s** después. El puente solo se entera del
   reinicio cuando lleva **150 s sin notificaciones** (`SILENCE_S = 150` en
   `coap_mqtt_bridge.py`), y entonces se vuelve a registrar. La primera línea de S después
   del reinicio es justamente el puente intentando con la sesión vieja
   (`DTLS handshake failed (-0x7700), 1 so far`, 00:02:15). **El cuello de botella de la
   recuperación está en el puente, no en el firmware** (ADR-008).
2. **Un nodo que reinicia rápido pasa por una partición propia.** Tras el `stall`, C volvió
   como `leader` a los 3,2 s, y S, tras su reinicio, fue `leader` a los 16,2 s → `child`
   a los 17,9 s → `router` a los 46,4 s. **Las particiones se fusionaron solas en < 2 s**,
   sin intervención.
3. **El tiempo total de la válvula a prueba de fallos no se pudo cerrar.** Nuestra parte son
   **30,6 s** (de `leader` a `FAILSAFE`), pero la hora exacta del `denylist` no quedó en el
   log de S. Del corte a la válvula cerrada pasaron **entre 151 y 196 s**: no podemos
   afirmar que cumple la meta de 180 s. La mayor parte (**121–166 s**) es Thread
   declarando perdidos a los vecinos.
4. **Hueco de 19:07 a 19:17: los dos nodos inalcanzables a la vez.** El log del puente
   (`lab8_e2e.log` l. 288–341) muestra que, tras 150 s sin notificaciones, **el puente no
   pudo abrir sesión con ninguno de los dos nodos**: 26 handshakes agotados por nodo,
   intercalados, hasta `[north] session up` después del regreso del OTBR. Por la regla del
   Lab 7 (todos en rojo a la vez = infraestructura, no nodos), la causa está en el camino
   Wi-Fi ↔ OTBR. Eso coincide con el apagón, cuyo inicio anotado (19:13:55) es posterior al
   primer intento fallido (≈ 19:09). Ese tramo **no se usó para medir** reinicios.
5. **El watchdog en S se vio a medias.** Con la consola USB nativa, el reinicio del watchdog
   desconectó el puerto, y al reconectarse el monitor hizo **otro** reinicio por USB
   (`rst:0x15`). La prueba limpia del `rst:0xc (SW_CPU)` es la de C.

#### Para Samuel (arquitecto): go / no-go

**Veredicto: los nodos pasan; el sistema todavía no. GO condicionado a tres arreglos antes
del lunes.**

**Lo que pasó sin tocar una placa:**
- Con el Border Router apagado, la malla siguió regando sola (PUT `2.04` en 23 ms) y la flota
  volvió al tablero en **31–40 s** después de reconectarlo.
- La inundación no reinició ningún nodo.
- El watchdog sacó a un nodo colgado en 10 s.
- La válvula se cerró sola sin vecinos.
- La suite de punta a punta pasó **10/10**.
- **Nadie presionó un botón de reinicio para recuperar un nodo.**

**Lo que no pasa todavía:**

1. **Recuperación del tablero > 120 s en un reinicio** (north: 135 s). La causa está medida:
   el temporizador de silencio de 150 s del puente. **Arreglo:** bajar `SILENCE_S` a 90 s
   (por encima del heartbeat de 45 s) y volver a registrarse apenas `up` baje. La
   estimación es de ≈ 60–100 s.
2. **El puente se puede trabar.** Agota los observadores de un nodo si se reinicia mal
   (incidente del Lab 7) y tuvo un hueco de 7 min sin explicar. En campo no es una visita en
   camioneta, pero sí una finca "a ciegas". **Arreglo:** que el puente cancele sus
   observaciones al salir (GET con Observe = 1) y que corra como servicio con reinicio
   automático.
3. **No hay un único binario dorado:** S y C salieron de dos versiones de Zephyr distintas.
   **Arreglo:** compilar ambos nodos desde un mismo árbol y guardar el hash del `.bin`
   junto a `VERSION`.

**Lo que falta probar antes de firmar:** el **arranque en frío en el peor orden** y la
**prueba nocturna de 12 h** (hoy, ≈ 0,8 h sin reinicios no planeados).

---

## 3. Registros de decisiones de arquitectura (ADRs)

**ADR-001: Canal IEEE 802.15.4 para la red SoilSense — canal 25 (2475 MHz)**

*   **Contexto:** El 802.15.4 a 2,4 GHz comparte banda con Wi-Fi (canales de 20 MHz) y BLE.
    Hicimos dos barridos `ot scan energy 500` por día en el sitio de pruebas y anotamos los
    puntos de acceso Wi-Fi visibles (`nmcli`). La red `SCADA_LACEP` (87–90 % de señal) cambió
    del canal Wi-Fi 10 (día 1) al 2 (día 2), lo que muestra que el entorno Wi-Fi cambia y no se
    puede elegir canal con un solo barrido.

    Correspondencia: canal 802.15.4 *k* → f = 2405 + 5(*k* − 11) MHz; un canal Wi-Fi *w*
    ocupa ≈ (2412 + 5(*w* − 1)) ± 11 MHz.

    | Canal | f (MHz) | Día 1 barrido 1/2 | **Día 1 peor** | Wi-Fi encima (día 1) | Día 2 barrido 1/2 | **Día 2 peor** | Wi-Fi encima (día 2) |
    |---|---|---|---|---|---|---|---|
    | 11 | 2405 | −96 / −96 | −96 | 1 | −101 / −104 | −101 | 1 |
    | 12 | 2410 | −77 / −101 | −77 | 1 | −102 / −100 | −100 | 1, 2 |
    | 13 | 2415 | −88 / −94 | −88 | 1 | −97 / −101 | −97 | 1, 2 |
    | 14 | 2420 | −94 / −100 | −94 | 1 | −99 / −101 | −99 | 1, 2 |
    | 15 | 2425 | −97 / −103 | −97 | — (hueco 1–6) | −103 / −104 | −103 | 2 |
    | 16 | 2430 | −89 / −99 | −89 | 6 | −99 / −92 | −92 | 6 |
    | 17 | 2435 | −86 / −88 | −86 | 6 | −77 / −102 | −77 | 6 |
    | 18 | 2440 | −88 / −86 | −86 | 6 | −82 / −101 | −82 | 6 |
    | 19 | 2445 | −99 / −94 | −94 | 6 | −105 / −97 | −97 | 6 |
    | 20 | 2450 | −103 / −103 | −103 | 10 | −104 / −87 | −87 | — |
    | 21 | 2455 | −95 / −101 | −95 | 10, 11 | −104 / −99 | −99 | 11 |
    | 22 | 2460 | −83 / −95 | −83 | 10, 11 | −92 / −103 | −92 | 11 |
    | 23 | 2465 | −88 / −80 | −80 | 10, 11 | −103 / −67 | **−67 (el más ruidoso)** | 11 |
    | 24 | 2470 | −103 / −102 | −102 | 11 | −102 / −103 | −102 | 11 |
    | **25** | **2475** | **−96 / −96** | **−96** | **ninguno** | **−103 / −102** | **−102** | **ninguno** |
    | 26 | 2480 | −97 / −100 | −97 | ninguno | −101 / −101 | −101 | ninguno |

    *Valores en dBm (energía máxima del barrido de 500 ms, placa A). "Peor" = el más alto de
    los dos barridos, porque la interferencia Wi-Fi llega en ráfagas. Fuente:
    `lab1/logs/dia1_…_placaA.log` líneas 723–761 y `lab1/logs/dia2_…TX0_placaA.log` líneas 99–137.*

*   **Decisión:** Operar la red en el **canal 25 (2475 MHz)**. Respaldos en orden: **26**, luego **15**.
*   **Justificación:**
    1. **Queda fuera de todos los canales Wi-Fi observados los dos días** (1, 2, 6, 10, 11).
       Los canales 25 y 26 están por encima del borde superior del Wi-Fi 11 (2473 MHz), así que
       no dependen de dónde se muevan las redes de los canales 1–11.
    2. **Fue estable en el peor caso:** −96 dBm (día 1) y −102 dBm (día 2), y nunca tuvo picos. En
       cambio, el canal 20, que fue el más silencioso el día 1 (−103), tuvo un pico de −87 el día 2;
       el 23 subió hasta −67, y el 12 y el 17 tuvieron ráfagas de −77. Elegimos por el **peor caso
       en varios días**, no por el mejor valor de un barrido.
    3. **Por qué no el 26:** tiene un ruido equivalente, pero en muchos reguladores y radios está
       limitado en potencia por la cercanía al borde de banda de 2483,5 MHz. Lo dejamos de respaldo.
       **Por qué no el 15:** está en el hueco entre Wi-Fi 1 y 6, pero el día 2 una red se pasó al
       canal Wi-Fi 2 y lo cubrió, así que depende de los vecinos.
    4. **Lección del día 1:** ese día se usó el canal 20 porque era el más silencioso del barrido,
       pero estaba debajo de Wi-Fi 10, que era la red más fuerte del sitio. Esta ADR corrige ese
       criterio.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated
*   **Revisión:** hay que repetir el barrido en cada finca antes del despliegue, porque el
    entorno de radio del campo es distinto al del campus.

---

**ADR-002: Topología de red — malla Thread (IEEE 802.15.4 + 6LoWPAN) en lugar de estrella tipo LoRaWAN**

*   **Contexto:** Un tractor aplastó un nodo del piloto y todo lo que dependía de él se
    apagó (Edwin). Necesitamos una red sin un punto único de falla en el campo, que lleve
    comandos de válvula con latencia baja y que respete el presupuesto de batería. Las dos
    opciones son: (a) **malla Thread**, donde cada router reenvía para sus vecinos y los
    enlaces son de decenas de metros (Lab 1: 40 m a 0 dBm y > 80 m a 20 dBm, en espacio
    abierto); (b) **estrella tipo LoRaWAN**, donde cada nodo habla directo con un gateway a
    kilómetros, en un solo salto y sin reenvío entre nodos.

    | Criterio | Malla Thread (medido en Labs 1–2) | Estrella tipo LoRaWAN (características del estándar) |
    |---|---|---|
    | Falla de un nodo intermedio | **Recuperación en 9 s** (3/3 corridas, objetivo < 120 s) | No hay nodos intermedios, pero **el gateway es punto único de falla** si no hay cobertura redundante |
    | Latencia de un comando | **≈ 15 ms por salto** (1 salto: 15,5 ms; 2 saltos: 30,3 ms) | Un nodo de Clase A solo recibe en las ventanas que siguen a su propio envío: un comando espera hasta el siguiente uplink, que es justo el problema de las 06:00 → 06:14 de Daniela |
    | Direccionamiento | IPv6 de extremo a extremo; ML-EID estable por nodo | No es IP; requiere un servidor de red y traducción |
    | Alcance por enlace | Decenas de metros; hacen falta varios saltos en 10 ha | Kilómetros; un gateway cubre la finca |
    | Energía | Los routers tienen RX siempre encendido (74 mA, Tabla 5-9) → **necesitan alimentación permanente**; las hojas pueden ser SEDs | Los nodos duermen casi siempre; muy bajo consumo |
    | Ancho de banda | 250 kb/s compartidos; CoAP cabe en una trama (Lab 3) | Tasas muy bajas y cargas pequeñas |

*   **Decisión:** Adoptar una **malla Thread** con una red troncal de **routers con
    alimentación permanente** (red eléctrica o panel solar) y **nodos de sensor/válvula a
    batería como sleepy end devices** (Lab 3). Cada nodo debe tener **al menos dos routers
    vecinos a distancia confiable**.
*   **Justificación:**
    1. **Resiliencia medida:** al eliminar el relay, el tráfico volvió en 9 s por el camino
       alterno, sin intervención humana, en las tres corridas.
    2. **Latencia de comandos:** ≈ 15 ms por salto. Incluso con 5 saltos, el RTT queda muy por
       debajo de los 200 ms de CoAP. Una estrella de Clase A no puede garantizarlo, porque el
       comando espera al siguiente uplink del nodo.
    3. **IPv6 nativo:** las aplicaciones (Lab 3+) direccionan cada válvula por su ML-EID, que
       es estable aunque cambie la topología (verificado: el RLOC de B cambió y su identidad no).
    4. **Costo aceptado:** los routers necesitan energía permanente y la red necesita más
       dispositivos que una estrella. Lo asumimos a cambio de resiliencia y de latencia de
       comando.
*   **Riesgos y condiciones:**
    - Thread admite como máximo **32 routers por partición**. Los 256 nodos del espaciamiento de
      20 m (Lab 1) deben ser en su mayoría end devices colgados de ≈ 30 routers troncales, que
      quedarían a ≈ 60 m entre sí en 10 ha. Ese tramo hay que **validarlo con la prueba de
      vegetación** pendiente del Lab 1.
    - La recuperación de 9 s depende de que haya tráfico hacia el vecino caído (§5, Q2). En
      enlaces sin tráfico, la detección depende de los anuncios MLE y puede tardar más.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

**ADR-003: Protocolo de aplicación en la red de radio — CoAP sobre UDP con cargas CBOR (en lugar de MQTT o HTTP/JSON)**

*   **Contexto:** El prototipo Wi-Fi del Lab 0 usaba HTTP/JSON y MQTT/JSON sobre TCP. En una
    trama 802.15.4 de 127 B, con ≈ 90–100 B útiles después de MAC y seguridad (Lab 2, Q1), y
    con nodos a batería, el protocolo de aplicación tiene que caber en **una trama por
    mensaje**, no depender de una conexión abierta y soportar tanto lecturas que se empujan
    (uplink) como órdenes confirmadas (downlink).
*   **Presupuesto de bytes medido (Tarea B):**

    | Intercambio | Solicitud | Respuesta | Paquetes |
    |---|---|---|---|
    | HTTP/JSON, lectura (Lab 0) | ~150 B + TCP | ~120 B + TCP | 7+ |
    | MQTT/JSON, lectura (Lab 0) | — | ~40 B + TCP | 1, sobre una conexión abierta |
    | **CoAP GET `/env/temp`** | **15 B** | **17 B** | 2 |
    | **CoAP notificación Observe** | — | **19 B** | 1 |
    | **CoAP PUT `/act/valve` (CON)** | **18 B** | **13 B** | 2 |

    Con UDP (8 B) e IPv6 comprimido con ML-EID en ambos extremos (≈ 19 B, Lab 2), el mensaje
    más grande (Observe, 19 B) ocupa ≈ 46 B a nivel IP y ≈ 67 B en la trama 802.15.4
    (+9 B de MAC con direcciones cortas, +6 B de seguridad auxiliar, +4 B de MIC, +2 B de FCS).
    **Todos los mensajes caben en una sola trama, con ≈ 60 B de margen** (§6.9).
*   **Decisión:** Usar **CoAP (RFC 7252) sobre UDP** en la malla, con **cargas CBOR
    (RFC 8949)** definidas por contratos y CDDL ([`docs/api.md`](../../docs/api.md)):
    `/env/temp` con GET + **Observe** (notificaciones NON por umbral y heartbeat CON) y
    `/act/valve` con **PUT CON** idempotente.
*   **Justificación:**
    1. **Cabe en una trama:** 13–19 B de CoAP contra cientos de bytes de HTTP/JSON y el
       handshake de TCP. Sin fragmentación, cada mensaje es un solo paquete de radio.
    2. **Sin conexión:** UDP no necesita handshake ni mantener viva una sesión. Un nodo que
       duerme no puede sostener una conexión TCP (lo que MQTT necesita) sin despertar a
       mandar keep-alives.
    3. **Confiabilidad a la medida:** CON da confirmación y reintentos donde importan
       (órdenes de válvula: `2.04` o `ResponseTimeout` a los ≈ 82 s); NON evita ese costo
       donde una pérdida no importa (lecturas que se repiten).
    4. **Observe** pone al nodo, que es quien sabe cuándo cambia el valor, a decidir cuándo
       transmitir: 30 mensajes en 5 min contra 300 de un sondeo a 1 Hz (Tarea C).
    5. **Por qué no MQTT en la radio:** necesita TCP y un broker con una conexión abierta por
       cliente. Ni la conexión ni sus keep-alives caben en el presupuesto de energía de un
       SED, y un broker es un punto central que la malla no necesita. MQTT sigue siendo una
       buena opción **del lado IP** (gateway → nube, Lab 5), donde sí hay energía y enlace
       estable.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

**ADR-004: Periodo de poll de las válvulas a batería (sleepy end devices) — 5 s**

*   **Contexto:** Un router tiene el receptor siempre encendido (74 mA) y agota 2 AA en
    ≈ 34 h (Lab 2). Las válvulas a batería deben ser **SED**: duermen y despiertan cada
    *T* segundos a preguntar a su padre si hay mensajes. *T* define a la vez la **latencia de
    las órdenes** (lo que le importa a Edwin) y la **vida de la batería** (lo que le importa a
    Daniela).
*   **Medido (Tarea E) y estimado (§6.10):**

    | Poll | RTT mín / prom / máx | Radio encendida para el poll | Corriente media (light-sleep) | 2× AA (2 500 mAh) |
    |---|---|---|---|---|
    | 1 s | 14 / 464 / 913 ms | 1 % | 0,92 mA | ≈ 3,7 meses |
    | **5 s** | **362 / 2 181 / 4 410 ms** | **0,2 %** | **0,33 mA** | **≈ 10 meses** |
    | 15 s | 397 / 6 411 / 14 089 ms | 0,07 % | 0,23 mA | ≈ 15 meses |

*   **Decisión:** **Periodo de poll de 5 s** para las válvulas a batería.
*   **Justificación:**
    1. **Cumple la latencia de Edwin:** el objetivo es < 5 s. A 5 s medimos un promedio de
       2,2 s y un máximo de 4,4 s. A 15 s, el máximo fue de 14 s, lo que la incumple.
    2. **Supera la meta de batería:** ≈ 10 meses contra la meta de 3 meses del Lab 1. A 1 s
       apenas se pasa (3,7 meses), sin margen para el sensor, el actuador ni la
       autodescarga.
    3. **Rendimientos decrecientes:** con ≈ 10 ms de radio por poll, el costo del poll
       (74 mA × 10 ms / *T*) iguala a la corriente de light-sleep (180 µA) a los **≈ 4 s**.
       Por encima de eso, alargar *T* casi no mejora la batería (de 10 a 15 meses al pasar
       de 5 a 15 s) pero triplica la latencia.
*   **Consecuencia aceptada:** la primera retransmisión CoAP (2–3 s) es más corta que el poll
    (5 s), así que algunas órdenes llegan **dos veces** (3 de 5 en la Tarea E). Esto es
    inofensivo **solo porque `/act/valve` es idempotente** (estado absoluto `{"v": 0|1}`,
    nunca "alternar"). Alternativa a evaluar: subir el `ACK_TIMEOUT` del gateway por encima
    del periodo de poll para los SED (Tarea G, no realizada), a costa de tardar más en
    detectar una válvula caída.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

---

**ADR-005: Un solo Border Router para el piloto**

*   **Contexto:** La malla Thread es una isla IPv6. Para que el celular de Daniela, el portátil
    de la flota y la nube la alcancen hace falta un OpenThread Border Router (OTBR): aquí, una
    ESP32-S3 (Wi-Fi) que maneja la radio 802.15.4 de un ESP32-C6 (RCP) por UART. La pregunta es
    cuántos OTBR necesita el piloto y qué pasa cuando el único que hay se cae.
*   **Medido (Lab 5, Tareas D–F):**

    | Camino | Valor |
    |---|---|
    | Dentro de la malla, C → S (`ot ping`) | 13,3 ms (Lab 3: 12,0 ms) |
    | Portátil → OTBR (Wi-Fi, ahorro apagado) | 9,0 ms (mediana 8,2 ms) |
    | Portátil → S (`ping -6`) | mediana 38 ms; promedio 115,6 ms con 3 ráfagas del Wi-Fi |
    | Portátil → S (CoAP GET) | **33 ms** de mediana (46 ms en una repetición) |
    | Latencia que agrega el OTBR (§6) | **≈ 30 ms** (medianas); 106,6 ms con promedios |
    | NAT64, S → 8.8.8.8 | **78,5 ms** |
    | OTBR apagado, C → S `PUT /act/valve` | **`2.04`**: funciona |
    | OTBR de vuelta (con `autostart.conf`) | Leader y `br state` = running, **sin intervención** |

*   **Decisión:** **Un único OTBR** para el piloto, alimentado de la red eléctrica, con el
    ahorro de energía del Wi-Fi **apagado** y con `autostart.conf` (credenciales Wi-Fi y
    dataset en flash).
*   **Justificación:**
    1. **Lo que se pierde con el OTBR caído es solo el acceso desde fuera.** En la Tarea F, con
       la S3 desenchufada, una orden desde dentro de la malla se cumplió (`2.04`, registrada
       en S). En el apagón del Lab 8, C leyó a S en 22 ms y le abrió y cerró la válvula en 23 ms.
       **La malla riega sola; el OTBR solo le da ventana al exterior.**
    2. **El costo del borde es pequeño:** ≈ 30 ms sobre una lectura de 33–46 ms, muy por
       debajo de los 100 ms de la meta. Con el ahorro apagado, el salto Wi-Fi cuesta 9 ms en vez
       de 292 ms con picos de 1 s.
    3. **Se recupera solo:** con `autostart.conf`, la S3 vuelve como leader con border routing
       activo sin que nadie pegue el dataset. Tras el apagón del Lab 8 los dos nodos volvieron
       al tablero en **31 y 40 s**.
    4. **Un segundo OTBR duplica hardware y configuración** (dos prefijos OMR, elección del
       BR primario) para proteger una función que en el piloto no es crítica para el riego.
*   **Riesgo aceptado (punto único de falla, solo para el acceso desde fuera):** mientras el
    OTBR esté caído, Daniela no ve el campo desde la casa, la flota no reporta y la nube no
    recibe datos. Mitigaciones:
    - el riego no depende del OTBR (lógica local, válvula a prueba de fallos del Lab 8);
    - el OTBR va en un tomacorriente con respaldo (UPS pequeña);
    - el tablero lo delata, porque **todos los nodos en rojo a la vez** = falla de
      infraestructura (Lab 7).
*   **Cuándo revisar la decisión:** cuando la finca tenga más de una zona fuera del alcance
    de radio de un solo OTBR, o cuando un contrato de servicio (SLA) exija acceso remoto
    continuo. Thread admite varios Border Routers en la misma red, así que agregar un segundo
    no cambia el firmware de los nodos.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

**ADR-006: Clave precompartida (PSK) o certificados para el piloto — PSK compartida**

*   **Contexto (memo de Edward):** con la clave del Wi-Fi de invitados, un atacante en la
    casa de la finca podía leer `/env/temp` y mandar `PUT /act/valve 1` (Lab 5). El Lab 6 pone
    los recursos detrás de **CoAPS** (DTLS 1.2, UDP 5684, `TLS_PSK_WITH_AES_128_CCM_8`).
*   **Modelo de amenazas (Tarea A, STRIDE), escrito el 2026-12-15 a las 16:15, antes de la
    Tarea B. La última columna se llenó después, con lo que pasó en el banco:**

    | Amenaza | Ataque concreto en la finca | Control esperado | Resultado en el banco |
    |---|---|---|---|
    | **I**: revelación de información | Alguien con la clave del Wi-Fi de invitados lee `/env/temp` con una app de CoAP | DTLS: cada mensaje cifrado con AES-128-CCM-8 | **Cerrado.** El 5683 no responde; la captura no contiene `a1 61 74` (Lab 6, Tareas B y D) |
    | **T**: manipulación de `/act/valve` | Ese intruso envía `PUT /act/valve 1` y abre la válvula | Sin la PSK no hay sesión, y sin sesión no se procesa ningún PUT | **Cerrado.** Con la clave falsa no hay respuesta ni línea en el log de S |
    | **S**: suplantación | Alguien se hace pasar por el tablero de Daniela | La PSK autentica a los dos extremos (Finished con MAC) | **Cerrado** para quien no tenga la clave; **abierto** para quien la saque de cualquier nodo (clave compartida) |
    | **D**: denegación de servicio | Muchas sesiones DTLS hasta llenar S | Límite de sesiones y expiración a los 120 s; cookie (HelloVerifyRequest) contra suplantación de IP | **Parcial.** S atiende 4 sesiones y la 5.ª se queda sin respuesta (Tarea F). En el Lab 7 apareció un segundo DoS: **llenar la tabla de 4 observadores**. El Lab 8 agrega el límite de 8 peticiones cada 10 s (`4.29`) |
    | **R**: repudio | Nadie puede saber quién abrió la válvula | Log de S con hora y dirección de origen | **Brecha:** la clave compartida no identifica a una persona, y el tablero es un proxy (todas las órdenes salen del portátil) |
    | **E**: elevación de privilegios | Alguien con el cable USB del OTBR o de un nodo lo controla todo | Ninguno en el lab: la consola no tiene autenticación | **Brecha** declarada (§7, §9) |

*   **Medido (Lab 6, Tareas B–D):**

    | | Valor |
    |---|---|
    | Handshake dentro de la malla (C → S) | **100 ms** |
    | Handshake a través del OTBR (portátil → S) | **164–165 ms** (6 vuelos, 3 idas y vueltas de ≈ 55 ms) |
    | GET en una sesión abierta | 22–23 ms en la malla; **36 ms** desde el portátil |
    | Bytes agregados por mensaje | **29 B** (13 + 8 + 8) |
    | Sesiones simultáneas por nodo | **4** |

*   **Costo de energía de la sesión (Tarea C).** Con la corriente de recepción del ESP32-C6
    (**74 mA**, datasheet v1.5, Tabla 5-9) y los tiempos medidos dentro de la malla:
    - un handshake mantiene la radio ocupada ≈ **100 ms** → 74 mA × 0,100 s = **7,4 mC**;
    - una lectura dentro de la sesión ≈ **22 ms** → 74 mA × 0,022 s = **1,6 mC**;
    - para que el handshake sea **< 10 %** del costo de la sesión:
      7,4 / (7,4 + N × 1,6) < 0,10 → **N > 9 × 100 / 22 ≈ 41 lecturas por sesión**.

    **Política de sesión:**
    - una sesión por cliente, abierta una vez y mantenida;
    - con Observe, el heartbeat de 45 s la renueva antes de que expire a los 120 s
      (`CONFIG_NET_SOCKETS_DTLS_TIMEOUT=120000`), así que 41 lecturas se acumulan en
      ≈ 31 min solo de heartbeats;
    - **nunca un handshake por lectura**: costaría 7,4 + 1,6 = 9,0 mC en vez de 1,6 mC, es
      decir, **≈ 5,6 veces** más energía por dato.
*   **Decisión:** **PSK compartida por la finca** para el piloto, una sesión DTLS por cliente
    y mantenida.
*   **Justificación:**
    1. **Cierra las amenazas del memo con evidencia:** el CoAP sin cifrar fue rechazado, la
       clave falsa fue rechazada en silencio y en el cable no hay ningún byte legible.
    2. **Barata en un nodo pequeño:** 3 idas y vueltas, ningún certificado que fragmentar en
       tramas de 127 B y una suite AES-CCM con acelerador AES en el C6. Un handshake con
       certificados ECDSA P-256 añade el envío de una cadena de varios cientos de bytes
       (varias tramas 802.15.4 por vuelo) y operaciones de curva elíptica en el nodo.
    3. **Operación simple para un piloto de 2 a 10 nodos en una sola finca.**
*   **Lo que la PSK compartida sacrifica:**
    - **Identidad por dispositivo:** el servidor no sabe *qué* nodo o cliente le habla, solo
      que conoce la clave (por eso la fila R del STRIDE sigue abierta).
    - **Revocación de un solo nodo:** si roban un nodo y le extraen la clave, hay que
      **cambiarla en todos**: una visita o una actualización por nodo.
*   **Tamaño de flota que obliga a cambiar:**
    - **Primer paso, antes de la segunda finca o de unos ~20 nodos:** cambiar a una
      **PSK por dispositivo**, con identidad = EUI-64 y clave derivada en el servidor a
      partir de una clave maestra. Así se revoca un nodo sin tocar los demás, y el costo de
      DTLS sigue igual.
    - **Certificados X.509 por dispositivo** cuando la flota pase de **~100 nodos**, cuando
      haya **varios clientes** (fincas) en la misma plataforma, o cuando terceros
      (integradores, auditores) deban verificar identidades sin conocer secretos.
    - A esa escala, una clave filtrada que obliga a regrabar cientos de nodos (o una campaña
      OTA firmada, Lab 8) cuesta más que el handshake extra.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

**ADR-007: Telemetría de salud y broker — `/sys/health` cada 60 s, broker local en el piloto**

*   **Contexto:** Edwin no puede revisar 200 nodos desde una consola. Cada nodo debe reportar
    su propia salud y esos datos deben salir de la malla hacia un tablero. Hay que decidir el
    periodo, si la salud va en un recurso aparte o dentro de `/env/temp`, y dónde vive el
    broker.
*   **Medido (Lab 7):**
    - una notificación de `/sys/health` = **45 B de CoAP**, con un payload CBOR de 30 B
      (`{"batt", "rssi", "up", "hsfail"}`) más 74 B en el registro DTLS;
    - la respuesta a un GET = 43 B (`lab7_S.log`);
    - en el Lab 8, con `"ver": "1.0.0"`, sube a 52–55 B.
*   **Periodo de 60 s, con su costo en radio:**

    | Componente por reporte (CON) | Cálculo | Tiempo |
    |---|---|---|
    | Trama con la notificación | 45 B de CoAP + 29 B de DTLS + ≈ 30 B de 6LoWPAN, UDP y MAC ≈ 104 B (1 trama) × 32 µs/B | ≈ 3,3 ms |
    | Acceso al canal (CSMA-CA, retroceso promedio) | | ≈ 2,2 ms |
    | ACK de la MAC + tiempos de giro | | ≈ 0,6 ms |
    | ACK de CoAP del puente (DTLS 33 B + encabezados ≈ 65 B) + su ACK de MAC | 65 B × 32 µs/B + giro | ≈ 2,6 ms |
    | **Total por reporte** | | **≈ 9 ms** |

    - **Por día:** 1 440 reportes × 9 ms ≈ **13 s/día de radio activa** (0,015 % del tiempo).
    - **En carga:** como peor caso, 7 s en TX a +20 dBm (305 mA) y 6 s en RX (74 mA) dan
      ≈ 2,6 C/día ≈ **0,7 mAh/día**, ≈ 260 mAh/año, ≈ **10 % de dos pilas AA de 2 500 mAh por
      año**.
    - Con un periodo de 10 min serían ≈ 1,3 s/día, pero un nodo callado tardaría hasta 30 min
      en ponerse rojo.
*   **Decisión:** **`/sys/health` como recurso propio y observable, con un reporte cada
    60 s (CON); broker Mosquitto local, con InfluxDB y Grafana en Docker en el portátil de la
    finca durante el piloto, y broker en la nube con TLS (8883) como opción.**
*   **Justificación:**
    1. **El periodo lo fija la detección, no la deriva.** La batería y el uptime cambian en
       horas, pero el tablero declara muerto un nodo a los **150 s sin reportar**: con 60 s,
       un reporte perdido no dispara una falsa alarma (2,5 periodos) y la meta de **< 3 min**
       se cumple por diseño. El `hsfail` también se ve en el siguiente reporte: **71 s**
       medidos en el simulacro de clave incorrecta.
    2. **Recurso aparte, no metido en `/env/temp`:**
       - **Otra audiencia** (Edwin, Gustavo, no Daniela) y **otra cadencia** (periódica, no
         por umbral).
       - **Costo:** meterla en `/env/temp` agregaría ≈ 24 B a **cada** notificación de
         temperatura (6 → 30 B), y esas van por umbral, a veces decenas por hora en el
         Lab 3.
       - **Contrato estable:** `/env/temp` mantiene su CDDL de un solo campo (Labs 3–4) y
         los clientes que solo quieren la temperatura no reciben datos de operación.
    3. **Broker local en el piloto:**
       - la telemetría **no sale de la finca** sin una decisión de Daniela (§7);
       - funciona **sin Internet**;
       - el piloto no depende de una cuenta en la nube.
    4. **El puente es la arquitectura; el broker, una línea de configuración.** Lo que
       resuelve el problema es `coap_mqtt_bridge.py`:
       - mantiene **una sesión DTLS por nodo**;
       - **observa** los dos recursos;
       - **descifra, decodifica el CBOR y republica en JSON** con tópicos por nodo;
       - se vuelve a registrar cuando un nodo calla.

       Llevarlo a la nube no toca ni nodos ni puente: es `--broker <host> --port 8883
       --cafile ca.pem` (opción de la Tarea E, no realizada en el banco).
*   **Consecuencias aceptadas:**
    - **El puente es un punto único de falla de la visibilidad** (no del riego). Si se cae, el
      tablero pone todo en rojo (Lab 7, 17:41 → 17:47).
    - **Su temporizador de silencio de 150 s retrasa la vuelta al tablero tras un reinicio**
      (Lab 8: 135 s).
    - **Si se reinicia sin cancelar sus observaciones, agota los 4 observadores del nodo**
      (incidente del Lab 7).

    Las tres correcciones están en el ADR-008.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

**ADR-008: Endurecimiento del Golden Master v1.0.0**

*   **Contexto (Samuel):** el piloto tiene una compuerta go/no-go. El binario se congela como
    `lab8_golden` v1.0.0 y debe recuperarse solo ante el guion del caos. Hay que fijar tres
    parámetros: el retraso de la válvula a prueba de fallos, el límite de tasa y dónde vive la
    clave.
*   **Medido (Lab 8):**

    | Mecanismo | Valor configurado | Evidencia |
    |---|---|---|
    | Válvula a prueba de fallos | `LAB_FAILSAFE_S = 30` | `leader` 00:24:24.236 → **`FAILSAFE … closing it` 00:24:54.861 (30,6 s)**. Thread tardó **121–166 s** en declarar perdidos a los vecinos; total del corte a la válvula cerrada: **151–196 s** |
    | Límite de tasa | `LAB_RATE_LIMIT_MAX = 8` en `LAB_RATE_LIMIT_WINDOW_S = 10` | **Primer `4.29` en la petición 9**; `retry in 9 s` (Max-Age); estrés de 20 GET espaciados: **20/20** |
    | Watchdog | `LAB_WATCHDOG_S = 10`, respaldo por hardware | `health stall` → **`rst:0xc (SW_CPU)`** a los 10 s → de vuelta en la red sin intervención |
    | Reunión automática a la red | `thread_autostart` | `child` a los 2,5 s, `router` a los 2,6–89,6 s según el estado guardado |
    | Clave | `secrets.conf` ignorado por git | `.gitignore:28`; `git grep` sin resultados |

*   **Decisiones:**
    1. **Retraso de la válvula a prueba de fallos: 30 s después de que Thread declara que no
       quedan vecinos.**
       - **Más corto** casi no adelanta el cierre, porque el tiempo lo domina Thread
         (121–166 s), y cerraría la válvula en cada reinicio de un vecino. Un router que
         reinicia vuelve en 2,6–46 s, y un nodo con otro vecino nunca dispara el temporizador:
         en el apagón del OTBR, S siguió con C como vecino y no se cerró nada.
       - **Más largo** solo agrega agua: con 3 minutos de cierre total en el peor caso, la
         pérdida es menor a un turno de riego (lease de 30 min, Lab 3).
       - El total medido (151–196 s) **no permite afirmar** la meta de < 180 s. La palanca
         que sí la asegura es Thread y no nuestro temporizador: bajar el tiempo de espera de
         los vecinos de un router queda como trabajo futuro.
    2. **Límite de tasa: 8 peticiones por cliente cada 10 s.**
       - Las notificaciones Observe **no** pasan por el limitador, así que el puente, que solo
         hace 2 GET al registrarse, nunca lo alcanza.
       - Un usuario humano tampoco: el estrés de 20 GET espaciados pasó 20/20.
       - Una ráfaga sí lo alcanza (`4.29` en la 9.ª).
       - **Brecha:** cuenta por dirección IPv6 de origen, así que un atacante con muchas
         direcciones lo evade. Además, todos los clientes detrás del puente o del tablero
         comparten la dirección del portátil.
    3. **La clave vive en `secrets.conf` en el lab y nunca en git.** En producción:
       - una **clave por dispositivo** (ADR-006), inyectada en fábrica en almacenamiento
         seguro;
       - **cifrado de flash** del ESP32-C6 y un proveedor de claves PSA ITS seguro. El
         arranque avisa que el actual no lo es:
         `Using a potentially insecure PSA ITS encryption key provider`;
       - nunca en el repositorio ni en la línea de compilación.
    4. **Watchdog de 10 s** sobre el hilo de lectura y la cola de trabajo del sistema. Cubre
       el caso del firmware colgado sin intervención: un reinicio cuesta < 2 min de tablero,
       contra una visita en camioneta.
*   **Correcciones que exige el resultado de los simulacros (para la v1.0.1 del puente y del
    proceso de build):**
    1. **`SILENCE_S` del puente de 150 → 90 s**, y volver a registrarse apenas `up` baje.
       Hoy, un nodo que reinicia vuelve a la red en segundos pero al tablero en 135 s, por
       encima de los 120 s de la meta.
    2. **Cancelar las observaciones al salir** (GET con Observe = 1) y correr el puente como
       servicio con reinicio automático (incidente de los observadores, Lab 7).
    3. **Un único build reproducible:** los dos nodos desde el mismo árbol y la misma versión
       de Zephyr, con el hash SHA-256 del `.bin` registrado junto a `VERSION`. Hoy S (v4.4.0)
       y C (v4.5.0-rc3) son el mismo código fuente pero no el mismo binario.
*   **Pilar 2 (actualización de firmware firmada): no implementada; brecha documentada con
    plan.**
    1. MCUboot como bootloader, con dos ranuras. La imagen de v1.0.0 pesa ≈ 669 KB, y en los
       4 MB de flash caben dos ranuras de 1,5 MB.
    2. Imágenes firmadas con ECDSA P-256 y clave privada fuera del repo.
    3. Transporte por CoAPS con transferencia por bloques (RFC 7959), o SMP sobre CoAP.
    4. Prueba de arranque con reversión automática si la imagen nueva no reporta salud en
       5 min.
*   **Estado:** [ ] Proposed | [x] Accepted | [ ] Deprecated

---

## 4. Mapeo ISO/IEC 30141

### Mapeo de dominios

```mermaid
graph LR
    subgraph PED [Physical Entity Domain]
        Air[Medio RF 2,4 GHz: patio / pasillo]
        WiFi[Interferencia Wi-Fi: canales 1, 2, 6, 10, 11]
        Obs[Obstáculos y suelo: muros, personas, reflexión en el suelo]
    end
    subgraph SCD [Sensing & Controlling Domain]
        Antenna[Antena PCB / cerámica] <--> Radio[Radio 802.15.4 ESP32-C6] <--> MCU[CPU RISC-V + Zephyr + OpenThread]
    end
    Air <-->|propagación, n ≈ 2| Antenna
    WiFi -->|ruido / colisiones| Antenna
    Obs -->|multitrayecto, desvanecimiento| Antenna
    style PED fill:#dbeafe,stroke:#2563eb
    style SCD fill:#fef3c7,stroke:#d97706
```

| Componente | Dominio ISO | Justificación |
|---|---|---|
| Medio RF de 2,4 GHz (aire del patio y del pasillo) | PED | Entidad física por la que se propaga la señal; su atenuación (n ≈ 2) es lo que se midió. |
| Redes Wi-Fi vecinas (SCADA_LACEP y otras) | PED | Fuentes de energía en la banda que no controlamos; aparecen como ruido en el barrido (ADR-001). |
| Suelo, muros, personas, vegetación (futuro) | PED | Causan reflexión, multitrayecto y atenuación; explican los huecos de 10 m y 25 m y la diferencia entre pasillo y patio. |
| Antena de cada placa | SCD (frontera con el PED) | Convierte los bits del SCD en ondas del PED y al revés; su ganancia negativa explica ≈ 16 dB de diferencia con Friis (§5). |
| Radio 802.15.4 del ESP32-C6 | SCD | Modula O-QPSK/DSSS, mide RSSI y energía, hace CCA y retransmisiones. |
| MCU ESP32-C6 + Zephyr + OpenThread | SCD | Controla el nodo; mantiene el dataset Thread en NVS y la red (leader/router). |
| Enlace A↔B (Thread, red 0x76a8) | Proximity networking (SCD↔SCD) | Así llama la norma al enlace de corto alcance entre dispositivos; es lo que se caracterizó. |
| Laptop / PC con consola serial (Linux `west espressif monitor`, Windows PuTTY) | Fuera del sistema (herramienta de prueba) | Solo registra los datos de la prueba; no forma parte del producto. |

### Capacidades del componente (ISO/IEC 30141 §9, Tablas 9–10)

| Categoría | Subcategoría | Componente/Función | Activa/Latente | Por qué | Lab |
|---|---|---|---|---|---|
| Transducer | Actuación | LED integrado | **Latente** | El hardware existe, pero `lab1_radio` no lo maneja (no hay GPIO ni LED en `prj.conf`/devicetree). | 1 |
| Data | Transferencia | Radio 802.15.4 TX/RX | **Activa** | Es lo que se midió: más de 6 000 pings y barridos de energía. | 1 |
| Data | Almacenamiento | NVS (flash) | **Activa** | `CONFIG_NVS=y` guarda el dataset Thread; después de reiniciar, la placa vuelve a la red sin un dataset nuevo. `txpower` **no** se guarda (verificado: volvió al valor por defecto cuando se descargó el PC de B). | 1 |
| Interface | Red | Interfaz de red 802.15.4 / Thread | **Activa** | `CONFIG_NET_L2_OPENTHREAD=y`; red 0x76a8 formada, A leader, B router. | 1 |
| Interface | Humano/máquina | Shell OpenThread por USB serial | **Activa** | `CONFIG_OPENTHREAD_SHELL=y`; toda la prueba se operó por comandos `ot …`. | 1 |
| Supporting | Sincronización de tiempo | Hora de red / SNTP | **Latente** | No hay cliente de hora ni marcas de tiempo; los logs no tienen hora del nodo. | 1 |
| Supporting | Seguridad | Criptografía por hardware (AES/SHA del ESP32-C6) | **Latente como función de HW** | Thread cifra las tramas MAC (AES-128-CCM con la network key), pero no comprobamos si lo hace el acelerador del chip o mbedTLS en software. Se revisará en el Lab 6. | 1 → 6 |
| Other radios | — | BLE 5 | **Latente** | Comparte radio de 2,4 GHz; no está habilitado en `prj.conf`. | 1 |
| Other radios | — | Wi-Fi 6 | **Latente** | No está habilitado; además el nodo no debe generar más interferencia de la necesaria (§7). | 1 |
| Other radios | — | USB (Serial/JTAG) | **Activa** | Transporte de la consola y del flasheo. En la Super Mini (B) es el único puerto, por eso se usa `usb_console.conf/.overlay`. | 1 |
| Transducer | Actuación | LED RGB (WS2812, GPIO8) | **Activa desde el Lab 2** | `lab2_mesh` lo usa para mostrar el rol Thread: apagado = disabled, rojo = detached, amarillo = child, verde = router, azul = leader (`CONFIG_LED_STRIP=y`). | 2 |
| Interface | Red | Enrutamiento en malla (MLE, router table, reenvío) | **Activa desde el Lab 2** | B reenvió 40 tramas por 20 pings A→C; las rutas se recalculan solas (§6.7). | 2 |
| Interface | Red | Filtro MAC (`ot macfilter`) | **Activa solo en pruebas** | `CONFIG_OPENTHREAD_MAC_FILTER=y`, para forzar la topología en el escritorio; **no** se guarda al reiniciar. | 2 |

### Lab 2 — La malla en el SCD y su servicio al ASD

```mermaid
graph LR
    subgraph SCD [Sensing & Controlling Domain]
        A[Leader A<br/>ID 55] <-->|LQ 3| B[Router B<br/>ID 60 → 48]
        B <-->|LQ 3| C[Router C<br/>ID 53]
        A -.->|LQ 1: enlace de respaldo| C
    end
    subgraph ASD [Application & Service Domain]
        App[Tráfico IPv6 de aplicación<br/>CoAP desde el Lab 3]
    end
    SCD -->|alcanzabilidad por ML-EID| ASD
    style SCD fill:#fef3c7,stroke:#d97706
    style ASD fill:#dcfce7,stroke:#16a34a
```

| Componente | Dominio | Justificación |
|---|---|---|
| Routers, enlaces y MLE (descubrimiento, anuncios, router table) | SCD, subsistema de comunicación | Mantienen la red de proximidad entre dispositivos; la malla vive dentro del SCD. |
| Filtro MAC del escritorio | SCD (herramienta de prueba) | Solo simula distancia; no es parte del producto. |
| ML-EID de cada nodo | Frontera SCD → ASD | Es el identificador estable que los servicios del ASD usan para direccionar cada nodo desde el Lab 3. |
| Futuro servicio CoAP (`/env/temp`, `/act/valve`) | ASD | Consume la alcanzabilidad que ofrece la malla. |

#### Clasificación de direcciones (Tarea C)

Valores tomados de `ot ipaddr` / `ot ipmaddr` en las tres placas (`lab2_A.log`, `lab2_B.log`
l. 117–141, `lab2_C.log` l. 112–136). Prefijo mesh-local `fd0c:5cc0:af9c:3d80::/64`.

| Dirección (ejemplo de A) | Tipo | Alcance | Uso |
|---|---|---|---|
| `fe80::a875:f3fd:d35a:1eae` | **Link-local** | Un salto de radio | MLE y descubrimiento de vecinos |
| `fd0c:…:3d80:0:ff:fe00:dc00` | **RLOC** | Toda la malla | Enrutamiento; codifica router ID + child ID, así que **cambia con la topología** |
| `fd0c:…:3d80:0:ff:fe00:fc00` (solo el leader) | **ALOC** (leader) | Toda la malla | Anycast del *servicio* de leader, no de un nodo |
| `fd0c:…:3d80:ef13:e264:d418:e747` | **ML-EID** | Toda la malla | Identidad estable del nodo, para las aplicaciones |

**Derivación 1: link-local a partir del extaddr.** El IID es el extaddr con el **bit U/L
(valor 0x02) del primer byte** invertido:

| Placa | extaddr | Primer byte → invertido | IID link-local | ¿Coincide con `ot ipaddr`? |
|---|---|---|---|---|
| A | `aa75f3fdd35a1eae` | 0xAA (1010 1010) → 0xA8 (1010 1000) | `a875:f3fd:d35a:1eae` | ✓ |
| B | `82cf0afbbe91fbc9` | 0x82 → 0x80 | `80cf:0afb:be91:fbc9` | ✓ |
| C | `1adc06d19ddca89c` | 0x1A → 0x18 | `18dc:06d1:9ddc:a89c` | ✓ |

**Derivación 2: router ID a partir del RLOC16.** El router ID son los **6 bits superiores**
(RLOC16 >> 10); los 10 bits inferiores (child ID) valen 0 en un router:

| Placa | RLOC16 | Binario | Router ID | En la router table de A |
|---|---|---|---|---|
| A | `0xDC00` | **110111**00 0000 0000 | 55 | 55 ✓ |
| B | `0xF000` | **111100**00 0000 0000 | 60 | 60 ✓ |
| C | `0xD400` | **110101**00 0000 0000 | 53 | 53 ✓ |
| B (después de reingresar) | `0xC000` | **110000**00 0000 0000 | 48 | 48 ✓ (`lab2_A.log` l. 1802) |

**Multicast:** las tres placas, como routers, tienen `ff02::1`, `ff03::1` (todos los nodos),
**`ff02::2` y `ff03::2` (todos los routers)**, `ff03::fc` y los dos grupos de prefijo
`ff32:40:…` / `ff33:40:…`. Según la teoría, `ff02::2` y `ff03::2` son los que desaparecen en
un child. **Lo que observamos:** B como child (al reingresar, `lab2_B.log` l. 271) y C forzada
a child con `ot routereligible disable` (`lab2_C.log` l. 252–265) **conservaron** ambos grupos.
Nuestra explicación: el firmware se compila como **FTD** (el log de compilación dice
`OT_FTD=ON`, `OT_MTD=OFF`), y un dispositivo Thread completo sigue suscrito a los grupos de
routers aunque esté como child (puede volver a ser router). Quienes los pierden son los end
devices mínimos (**MTD**: MED/SED). **Confirmado en el Lab 3:** al poner S en modo mínimo
sleepy con `ot mode -`, `ot ipmaddr` mostró solo `ff02::1`, `ff03::1`, `ff03::fc` y los dos
grupos de prefijo: **`ff02::2` y `ff03::2` desaparecieron** (`lab3_S.log` l. 176–182). Los grupos
de routers dependen del **modo** del dispositivo (FTD o MTD), no de su rol momentáneo de child.

#### Functional viewpoint — Roles Thread, función y perfil de energía

Consumos tomados del datasheet del ESP32-C6: RX 802.15.4 = 74 mA y TX a 0 dBm = 119 mA
(Tabla 5-9); light-sleep = 180 µA y deep-sleep = 7 µA (Tabla 5-11).

| Rol | Función | Radio | Perfil de energía | Uso en SoilSense |
|---|---|---|---|---|
| **Leader** | Router que además asigna router IDs y mantiene los datos de red; si cae, se elige otro | RX siempre encendido | ≈ 74 mA continuos → **alimentación permanente** | El gateway / border router (Lab 5) |
| **Router** | Reenvía tráfico, mantiene la router table y acepta children | RX siempre encendido | ≈ 74 mA continuos → 2×AA duran ≈ 34 h | Red troncal con alimentación de red o solar |
| **REED** | End device que puede ascender a router si la malla lo necesita | RX siempre encendido | Igual que un router | Nodos con energía que dan redundancia |
| **End device (FED/MED)** | Hoja: no reenvía; habla con su router padre | RX encendido | Alto; no sirve a batería | Poco útil en campo |
| **Sleepy end device (SED)** | Hoja que apaga la radio y consulta (poll) a su padre periódicamente | RX solo durante el poll | Promedio de ≈ cientos de µA según el periodo de poll (Lab 3) | **Sensores y válvulas a batería** |

**Para la meta de 3 meses del Lab 1:** con 2×AA (≈ 2 500 mAh), 3 meses (≈ 2 160 h) exigen un
promedio de ≤ 1,2 mA. Un router (74 mA) está ≈ 60 veces por encima. Solo un SED con un
periodo de poll de segundos y el resto del tiempo en sleep puede cumplirla; el cálculo
detallado va en el Lab 3 (ADR-004).

### Lab 3 — Contratos de la API como entidades del ASD

La API que el resto del sistema consume vive en el **ASD**: las URIs, los métodos, los
contratos CBOR/CDDL y los patrones de interacción (Observe, CON). La malla, UDP e IPv6 siguen
en el **SCD**, y también el poll del SED con su padre, porque pertenece al subsistema de
comunicación del dispositivo y no a la aplicación.

```mermaid
graph LR
    subgraph ASD [Application & Service Domain]
        T["/env/temp<br/>GET · Observe · NON + heartbeat CON"]
        V["/act/valve<br/>PUT · GET · CON"]
        D["Tablero de Daniela<br/>dashboard_coap.py"]
    end
    subgraph SCD [Sensing & Controlling Domain]
        Mesh["UDP · IPv6/6LoWPAN · malla Thread"]
        Poll["Poll del SED con su padre (MLE)"]
        Sens["Sensor de temperatura (simulado)"]
        Valv["Válvula (LED blanco = abierta)"]
    end
    D --> T
    D --> V
    T --> Mesh
    V --> Mesh
    Mesh -.-> Poll
    Sens --> T
    V --> Valv
    style ASD fill:#dcfce7,stroke:#16a34a
    style SCD fill:#fef3c7,stroke:#d97706
```

CoAP está en el **plano funcional** (los datos y las órdenes). MLE de Thread (Lab 2) mantiene
la malla y el enlace del SED con su padre en el **plano de gestión**.

#### Contrato 1 — `/env/temp` (temperatura del aire) · entidad ASD

| Campo | Valor |
|---|---|
| Métodos | `GET`, `GET` + Observe (RFC 7641) |
| Content-Format | `60` (`application/cbor`) |
| Carga | `{"t": float16}` en °C, siempre 6 bytes |
| Max-Age | 60 s |
| Política de Observe | notificación **NON** si el valor se movió > 0,5 °C desde la última; heartbeat **CON** si pasan 45 s sin notificar |
| Puerto | UDP 5683 |

**Decodificación a mano** del primer GET (`lab3_S.log` l. 99: `CBOR a16174f94df5`),
verificada en cbor.me:

| Bytes | Significado CBOR | Valor |
|---|---|---|
| `A1` | tipo mayor 5 (mapa), 1 par | `{ … }` |
| `61 74` | tipo mayor 3 (texto), longitud 1, `0x74` | `"t"` |
| `F9` | tipo mayor 7, float de media precisión (IEEE 754 binary16) | — |
| `4D F5` | `0100 1101 1111 0101`: signo 0, exponente `10011` = 19 → 19 − 15 = **4**, mantisa `01 1111 0101` = 501 | (1 + 501/1024) · 2⁴ = **23,828 °C** |

S registró 23,82 °C. La pequeña diferencia es la cuantización de float16: entre 16 y 32 °C
el paso es 2⁴/1024 = **0,0156 °C**, muy por debajo de la exactitud de cualquier sensor del
Lab 4 (±0,5 °C). La misma regla da `4D ED` = 23,70 °C (segundo GET) y `4E 53` = 25,30 °C (script).

#### Contrato 2 — `/act/valve` (válvula de riego) · entidad ASD

| Campo | Valor |
|---|---|
| Métodos | `PUT` (fijar), `GET` (leer) |
| Carga de la solicitud | CBOR `{"v": 0 \| 1}` (Content-Format 60) o texto `0` / `1` sin Content-Format (el shell de OpenThread solo envía texto) |
| Carga de la respuesta | estado real en CBOR `{"v": 0 \| 1}`: `A1 61 76 00` cerrada, `A1 61 76 01` abierta |
| Códigos | `2.04 Changed` después de PUT · `2.05 Content` después de GET · `4.00 Bad Request` ante cualquier otra carga |
| Idempotente | **sí**: el mismo PUT dos veces deja el mismo estado (verificado: `OPEN, no change`, `lab3_S.log` l. 153–154) |
| Tipo de mensaje | **CON** obligatorio para órdenes (ADR-003) |

#### CDDL (RFC 8610) — esquema de ambas cargas · entidad ASD

```
env-reading = { t: float16 }        ; °C, exactitud según el sensor, válida durante Max-Age s
valve-state = { v: 0 / 1 }          ; 0 = cerrada, 1 = abierta
```

#### Desglose del encabezado CoAP (inferido de los tamaños que registró S)

| Mensaje | Encabezado | Token | Opciones | Marcador `FF` + carga | Total |
|---|---|---|---|---|---|
| GET `/env/temp` | 4 | 2 | Uri-Path `env` (4) + `temp` (5) = 9 | — | **15 B** ✓ |
| Respuesta 2.05 | 4 | 2 | Content-Format 60 (2) + Max-Age 60 (2) | 1 + 6 | **17 B** ✓ |
| Notificación Observe | 4 | 2 | Observe (2) + Content-Format (2) + Max-Age (2) | 1 + 6 | **19 B** ✓ |
| PUT `/act/valve` con texto `1` | 4 | 2 | Uri-Path `act` (4) + `valve` (6) = 10 | 1 + 1 | **18 B** ✓ |
| Respuesta 2.04 | 4 | 2 | Content-Format (2) | 1 + 4 | **13 B** ✓ |
| GET `/act/valve` | 4 | 2 | 10 | — | **16 B** ✓ |

Todos los totales coinciden con el log de S si el token mide 2 B (el valor que usa el cliente
de OpenThread). Sobre los 13–19 B de CoAP, un mensaje HTTP/1.1 solo en la línea de
solicitud y el encabezado `Host` ya ocupa más.

#### Capacidades nuevas del componente (Lab 3)

| Categoría | Subcategoría | Componente/Función | Activa/Latente | Por qué | Lab |
|---|---|---|---|---|---|
| Transducer | Sensado | Temperatura del aire (**simulada**, ±1 °C en 60 s) | **Activa (simulada)** | Sirve `/env/temp`; el sensor real llega en el Lab 4 | 3 |
| Transducer | Actuación | Válvula (representada por el LED blanco) | **Activa** | `PUT /act/valve` la abre/cierra; S responde con el estado real | 3 |
| Data | Procesamiento | Servidor CoAP + codificador CBOR (zcbor) | **Activa** | `CONFIG_COAP_SERVER=y`; contratos de `docs/api.md` | 3 |
| Interface | Red | Cliente CoAP de OpenThread (en C) | **Activa** | `ot coap get/put/observe` | 3 |
| Supporting | Energía | Modo sleepy end device (`ot mode -`, poll) | **Activa en la Tarea E** | RTT medido a 1/5/15 s; perdió `ff02::2`/`ff03::2` al volverse MTD | 3 |
| Supporting | Gestión | Descubrimiento `/.well-known/core` | **Latente** | Lo sirve el firmware, pero no lo consultamos (Tarea G opcional) | 3 |

### Lab 4 — Sensor real: PED, SCD, ASD y el punto de vista de confiabilidad

```mermaid
graph LR
    subgraph PED [Physical Entity Domain]
        Air[Temperatura del aire / suelo]
    end
    subgraph SCD [Sensing & Controlling Domain]
        Sensor["DS18B20 · 1-Wire GPIO18<br/>lectura cada 2 s, 12 bits"] --> Checks["Verificaciones de plausibilidad<br/>rango −40..85 °C · salto ≤ 5 °C en 10 s"]
        Checks --> Last["Última lectura buena + edad"]
    end
    subgraph ASD [Application & Service Domain]
        T["/env/temp<br/>Max-Age = 60 − edad · 5.03 · Observe"]
    end
    Air --> Sensor
    Last --> T
    TW["Trustworthiness §6.6<br/>(§9 de este DDR)"] -.- PED
    TW -.- SCD
    TW -.- ASD
    style PED fill:#dbeafe,stroke:#2563eb
    style SCD fill:#fef3c7,stroke:#d97706
    style ASD fill:#dcfce7,stroke:#16a34a
    style TW fill:#ffe4e6,stroke:#e11d48
```

| Elemento | Dominio | Justificación |
|---|---|---|
| Temperatura del aire (y del suelo en producción) | **PED** | Es la magnitud física que se quiere conocer; la sonda está sumergida en ella. La masa del tubo de acero define la respuesta lenta (≈ 6 s a la mitad de la subida) |
| Sonda DS18B20 y su bus 1-Wire (GPIO18, pull-up interno) | **SCD**, sensado | Convierte la temperatura en un número de 12 bits (0,0625 °C) en ≈ 750 ms por lectura |
| Verificaciones de plausibilidad (rango −40..85 °C; salto de más de 5 °C en menos de 10 s) | **SCD** | Filtran valores imposibles **antes** de que lleguen a la API: 90 °C y 31,5 °C fueron rechazados |
| Última lectura buena con su edad | **SCD** | Es la base de la frescura: de aquí salen el Max-Age y el 5.03 |
| Contrato `/env/temp` actualizado (exactitud, Max-Age, 5.03, fin de Observe) | **ASD** | Es lo que prometemos a los clientes; ver abajo |
| Punto de vista Trustworthiness | Transversal (no es un dominio) | Auditoría sobre los tres dominios, en §9 |

#### Contrato `/env/temp` actualizado (Lab 4) · entidad ASD

Mismo URI, métodos, carga `{"t": float16}` y política de Observe del Lab 3. Se agregan las
promesas sobre el **valor**:

| Campo | Valor para nuestro nodo |
|---|---|
| Sensor | DS18B20 impermeable, 1-Wire, resolución 12 bits = **0,0625 °C** |
| **Exactitud** | **±0,5 °C** entre −10 y +85 °C (datasheet del DS18B20); fuera de ese rango, ±2 °C. *Esta exactitud es la del datasheet: el offset real contra una referencia **no se midió** (§6.13), así que no está verificada para esta sonda en particular* |
| Lectura | cada 2 s; ≈ 761 ms por conversión (medido) |
| **Max-Age** | **60 s − edad de la lectura** (medido: 59–60 con dato fresco; 47 → 31 → 10 mientras el dato envejece) |
| **Plausibilidad** | se rechazan valores fuera de −40..85 °C o que saltan más de 5 °C respecto de una lectura de hace menos de 10 s; nunca se sirven |
| **Sin lectura fresca** | si ninguna lectura aceptada tiene menos de 60 s: `5.03 Service Unavailable`, Max-Age 10 (reintentar), carga de texto `no fresh reading` (`6e6f2066726573682072656164696e67`) |
| **Observe** | con lecturas frescas, igual que en el Lab 3; al perder la frescura, cada observador recibe **una** notificación 5.03 y **su observación termina** (RFC 7641 §4.2) |

```
env-reading = { t: float16 }    ; °C, DS18B20 ±0,5 °C (−10..85 °C), válida durante Max-Age s
```

#### Capacidades del componente (Lab 4)

| Categoría | Subcategoría | Componente/Función | Activa/Latente | Por qué | Lab |
|---|---|---|---|---|---|
| Transducer | Sensado | Temperatura **real**, DS18B20 | **Activa** | Reemplaza la simulación del Lab 3 detrás del mismo contrato | 4 |
| Data | Procesamiento | Verificaciones de plausibilidad y frescura | **Activa** | Rechazos registrados (`Rejected …`) y 5.03 a los 60 s | 4 |
| Supporting | Gestión | Contadores de lectura (`soilsense stats`) | **Activa** | Tasas de fallo medidas; se borran al reiniciar | 4 |
| Supporting | Gestión | Autorrecuperación del sensor | **Activa** | `Sensor back` en la primera lectura después de reconectar | 4 |

---

### Lab 5 — El OTBR como IoT gateway alojado en el SCD (Tabla A.3) y las cuatro redes (Tabla A.4)

**ISO/IEC 30141:2024, Anexo A, Tabla A.3 (patrón de sistema empresarial):** *"IoT gateways are
devices which connect SCD with other domains. IoT gateways provide functions such as protocol
conversion, address mapping, data processing, information fusion, certification, and equipment
management."* La Figura A.5 dibuja el gateway **dentro del SCD**. Nuestro OTBR (ESP32-S3 +
RCP ESP32-C6) es un **IoT gateway alojado en el SCD**, **no** el RAID: en el Lab 5 no hace
control de acceso ni intercambio de datos (eso llega en los Labs 6 y 7).

**Evaluación de las seis funciones de la Tabla A.3 con la evidencia del Lab 5:**

| Función (Tabla A.3) | ¿La hace el OTBR? | Evidencia |
|---|---|---|
| Conversión de protocolos | **Sí, en las capas 2–3** | 802.15.4 + 6LoWPAN (malla) ↔ 802.11 + IPv6 sin comprimir (Wi-Fi), y **NAT64** IPv6 ↔ IPv4 (`ot ping 8.8.8.8` → `fda3:d62e:1c20:2:0:0:808:808`, 78,5 ms). **No** convierte en la capa de aplicación: CoAP/CBOR cruza intacto (el mismo `a16174f94ea4` en el celular y en S) |
| Mapeo de direcciones | **Sí** | Anuncia el prefijo **OMR `fda3:d62e:1c20:1::/64`** dentro de la malla (S lo usa para su dirección por SLAAC), publica la ruta hacia ese prefijo en el Wi-Fi por **RIO** (el portátil la instala con `proto ra`) y mapea IPv4 en el prefijo **NAT64 `/96`** |
| Procesamiento de datos | **No** | El OTBR no abre los mensajes. La lectura, la plausibilidad y la frescura las hace S (Lab 4) |
| Fusión de información | **No** (llega en el Lab 7) | No combina datos de varios nodos. Lo hará el puente CoAP → MQTT (RAID, intercambio) |
| Certificación (autenticación) | **No** (llega en el Lab 6) | El 5683 queda abierto a cualquiera en el hotspot (§7). La autenticación será de punta a punta en los nodos (DTLS), no en el gateway |
| Gestión de equipos | **Mínima** | Consola local por USB, `autostart.conf` (credenciales Wi-Fi y dataset en flash). No hay gestión remota del OTBR ni de los nodos |

**Tabla A.4 (patrón de redes empresariales), con nuestras direcciones:**

| Red (Tabla A.4) | En SoilSense | Direcciones que vimos |
|---|---|---|
| **Proximity** | Malla Thread `SoilSense-GFT` (canal 25): S, C y la radio RCP del OTBR | Mesh-local `fde5:9930:380c:6952::/64` (S: ML-EID `…1032:e7e2:1e0b:4c4b`, RLOC `…:0:ff:fe00:cc00`); OMR `fda3:d62e:1c20:1::/64` (S: `…78b8:3ff3:d604:f49f`); link-local `fe80::fce6:2157:2f23:bda8` |
| **Access** | El Wi-Fi del OTBR en el hotspot `vivo Y53s` (2,4 GHz, canal 6, WPA2) | OTBR: IPv4 `10.227.100.62/24`, link-local `fe80::d605:92ff:fe7b:3028`, global `2803:1800:133f:38ae:d605:92ff:fe7b:3028`. Ruta anunciada: `fda3:d62e:1c20:1::/64 via fe80::d605:92ff:fe7b:3028` |
| **Services** | El tablero (`dashboard_coap.py`, :5000) en el portátil y el Internet IPv4 alcanzado por NAT64 | Portátil: `10.227.100.115`, `2803:1800:133f:38ae:70ac:14c9:6a43:b2bd` y la ULA del Wi-Fi `fd7e:e766:9e:7423:5138:2943:9889:8e73`. Nube: `8.8.8.8` ↔ `fda3:d62e:1c20:2::808:808` |
| **User** | El celular de Daniela en el hotspot | Pasarela del hotspot: `10.227.100.219`. El celular abre `http://10.227.100.115:5000` |

`ot ipaddr` de S, anotado (Lab 5, Tarea C):

```
fda3:d62e:1c20:1:78b8:3ff3:d604:f49f   ← OMR (nueva): prefijo del OTBR + IID por SLAAC. Alcanzable desde fuera de la malla
fde5:9930:380c:6952:0:ff:fe00:cc00     ← RLOC: depende del rol (router ID 51); cambia si cambia la topología
fde5:9930:380c:6952:1032:e7e2:1e0b:4c4b ← ML-EID: mesh-local estable, solo dentro de la malla (C la usó con el OTBR apagado)
fe80::fce6:2157:2f23:bda8              ← Link-local: solo para vecinos a un salto
```

### Lab 6 — El endpoint CoAPS como control de acceso del RAID

| Elemento | Dominio / punto de vista | Justificación |
|---|---|---|
| **Endpoint CoAPS en UDP 5684** (`TLS_PSK_WITH_AES_128_CCM_8`, identidad `soilsense-pilot`, una sesión por cliente, máximo 4) | **RAID, gestión de acceso** (Figura A.5) | Decide **quién** puede ejercer las capacidades del ASD. Sin la PSK no hay sesión, y sin sesión `/env/temp` y `/act/valve` no existen para el cliente |
| `/env/temp` y `/act/valve` | **ASD, sin cambios** | Mismos contratos y CDDL de los Labs 3–4. Solo cambió **cómo** se llega a ellos |
| OTBR | **SCD, IoT gateway** (sin cambios) | Sigue enrutando registros DTLS opacos: no tiene la clave ni la necesita |
| Cifrado de enlace de Thread (AES-CCM con la network key, salto por salto) + DTLS (de punta a punta, por sesión) | **Trustworthiness §6.6** (transversal) | **Hacen falta los dos:** la clave de red protege el aire de la malla de quien no está en ella, pero **termina en el OTBR**: en el Wi-Fi y en Internet, el CoAP del Lab 5 iba en claro. DTLS protege el dato **de extremo a extremo** a través del OTBR y del Wi-Fi, y autentica al **cliente**, no solo al nodo vecino. A la vez, una clave de red filtrada no da acceso a los recursos, y una PSK filtrada no permite unirse a la malla |

### Lab 7 — Señales de salud en el OMD y el puente como intercambio del RAID

```mermaid
graph LR
    subgraph SCD [SCD: los nodos]
        S["north (S)<br/>DS18B20"]
        C["south (C)<br/>simulado"]
    end
    subgraph ASD [ASD]
        T["/env/temp"]
        V["/act/valve"]
    end
    subgraph OMD [OMD]
        H["/sys/health<br/>batt · rssi · up · hsfail"]
    end
    subgraph RAID [RAID]
        AM["Gestión de acceso<br/>CoAPS :5684 (Lab 6)"]
        IX["Intercambio<br/>puente CoAP → MQTT (Lab 7)"]
    end
    subgraph UD [UD]
        G["Grafana :3000<br/>Edwin, Gustavo"]
        D["Tablero :5000<br/>Daniela"]
    end
    GW["OTBR<br/>IoT gateway en el SCD"]
    S --- T & V & H
    C --- T & V & H
    T & H -->|CoAPS vía| GW --> AM --> IX -->|MQTT JSON| M[(Mosquitto + InfluxDB)] --> G
    AM --> D
    style SCD fill:#fef3c7,stroke:#d97706
    style ASD fill:#dcfce7,stroke:#16a34a
    style OMD fill:#e0e7ff,stroke:#4f46e5
    style RAID fill:#fce7f3,stroke:#db2777
    style UD fill:#ffedd5,stroke:#ea580c
```

| Elemento | Dominio | Justificación |
|---|---|---|
| `/sys/health` (batería, RSSI del enlace, uptime, handshakes fallidos) | **OMD** (Operation & Management Domain) | El nodo informa **sobre sí mismo** a quien lo opera. No es dato del negocio: a Daniela no le sirve el RSSI; a Edwin, sí |
| **Puente `coap_mqtt_bridge.py`** | **RAID, subsistema de intercambio** | Expone datos del ASD y del OMD a consumidores fuera del sistema: descifra, decodifica el CBOR y republica en JSON por MQTT. Es la **fusión de información** de la Tabla A.3 que el OTBR no hacía (Lab 5) |
| Broker Mosquitto, Telegraf e InfluxDB | **RAID / frontera con los servicios** | Transporte y almacenamiento de los datos ya intercambiados |
| Grafana y el tablero de Daniela | **UD** (User Domain) | Donde las personas leen y actúan |
| OTBR | **SCD, IoT gateway** (sin cambios) | Sigue solo enrutando. **No** es el puente ni el control de acceso |
| Endpoint CoAPS | **RAID, gestión de acceso** (sin cambios) | El puente es un cliente más que presenta la PSK |

**¿El puente es un punto único de falla para la válvula o solo para la visibilidad?** **Solo
para la visibilidad.** Las órdenes a la válvula dentro de la malla no pasan por él (Lab 5,
Tarea F; apagón del Lab 8: PUT `2.04` en 23 ms sin OTBR ni puente en el camino), y la válvula
se cierra sola si se queda sin vecinos (Lab 8). Con el puente caído, Edwin y Gustavo quedan a
ciegas (todo en rojo, Lab 7) y el tablero de Daniela solo funciona si ella está en el mismo
Wi-Fi.

### Lab 8 — Barrido final: cada componente en su dominio

| Componente (v1.0.0) | Dominio ISO/IEC 30141 | Lab |
|---|---|---|
| Aire, suelo y agua de la parcela; obstáculos y Wi-Fi vecinos | PED | 1, 4 |
| Sonda DS18B20 (1-Wire, GPIO18) y su verificación de plausibilidad | SCD, sensado | 4 |
| Válvula (LED como actuador) con cierre por pérdida de vecinos | SCD, actuación | 3, 8 |
| ESP32-C6 + Zephyr + OpenThread (router, reunión automática, watchdog) | SCD | 1, 2, 8 |
| Malla Thread `SoilSense-GFT` (canal 25) | Red de proximidad | 2, 5 |
| OTBR (ESP32-S3 + RCP ESP32-C6, NAT64, `autostart.conf`) | SCD, IoT gateway | 5, 8 |
| Wi-Fi del hotspot | Red de acceso | 5 |
| `/env/temp`, `/act/valve` (contratos CDDL) | ASD | 3, 4 |
| `/sys/health` con `ver` | OMD | 7, 8 |
| Limitador de tasa (`4.29`) | RAID, gestión de acceso (protección del endpoint) | 8 |
| Endpoint CoAPS :5684 con PSK en `secrets.conf` | RAID, gestión de acceso | 6, 8 |
| Puente CoAP → MQTT | RAID, intercambio | 7 |
| Mosquitto, Telegraf, InfluxDB (Docker) | RAID / servicios (red de servicios) | 7 |
| Grafana y el tablero de Daniela | UD | 3, 5, 7 |
| `test_e2e.py`, consolas serie, Wireshark | Fuera del sistema (herramientas de verificación) | 6, 8 |

**No quedan cajas grises:** el RAID, que en el Lab 5 estaba vacío, hoy tiene sus dos mitades
(gestión de acceso en el Lab 6, intercambio en el Lab 7), y el OMD tiene `/sys/health`.

---

## 5. Reflexiones de primeros principios

### Modelo a priori y valores medidos

> **Nota de honestidad:** la columna de predicciones no se entregó antes del laboratorio. En
> vez de completarla después, presentamos un **modelo teórico** (espacio libre, Friis) que
> calculamos *después* de medir y lo comparamos con los datos. Lo dejamos explícito para que
> no se confunda con una predicción hecha antes.

Supuestos del modelo: f = 2475 MHz (λ = 0,121 m), antenas de 0 dBi, sin pérdidas de
implementación, PL(1 m) = 20·log10(4π/λ) = 40,3 dB.

| Cantidad | Predicción (antes del lab) | Modelo teórico (después) | Valor medido | Objetivo |
|---|---|---|---|---|
| Ruido, canal más silencioso | No registrada | ≈ −100 dBm (sensibilidad nominal) | **−103 dBm** (canal 15, día 2; canal 25: −102) | — |
| Ruido, canal más ruidoso | No registrada | Algún canal bajo un AP Wi-Fi fuerte | **−67 dBm** (canal 23, bajo Wi-Fi 11, día 2) | — |
| RSSI a 1 m | No registrada | −40 dBm (TX 0) / −20 dBm (TX 20) | **−57 / −56 dBm** (TX 0); **−34 / −30 dBm** (TX 20) | — |
| Caída por cada duplicación de distancia | No registrada | 6,0 dB (n = 2) | **6,0 dB** (TX 20, n = 2,01); 6,1 dB (pasillo, n = 2,03); 3,2 dB (TX 0, ajuste malo, σ = 6,9 dB) | Espacio libre: 6 dB |
| RSSI por debajo del cual PER > 1 % | No registrada | ≈ −100 dBm (sensibilidad del datasheet) | **≈ −79 dBm** (PER ≤ 2 % siempre que RSSI ≥ −78) | — |
| Alcance máximo confiable | No registrada | ≈ 300 m (TX 0, margen 10 dB) | **40 m** (TX 0, con huecos); **> 80 m** (TX 20, limitado por el patio) | > 20 m |

Lo que muestra la comparación: el modelo acertó en la **pendiente** (6 dB por duplicación) y
falló por mucho en el **nivel absoluto**: ≈ 16 dB menos señal a 1 m y un umbral ≈ 22 dB más
exigente. Las preguntas 1 y 2 explican esa diferencia.

![RSSI vs log10(distancia)](lab1/rssi_vs_log10d.png)

**Lab 1:**

1. **¿Por qué baja el RSSI con la distancia y cuánto por cada duplicación?**
   La antena emite potencia que se reparte sobre una esfera de área 4πd². La densidad de
   potencia cae como 1/d², y la potencia que capta la antena receptora (apertura efectiva
   ∝ λ²/4π) cae igual. La ecuación de Friis lo resume:
   P_r = P_t + G_t + G_r − 20·log10(4πd/λ). Al duplicar d, el término aumenta
   20·log10(2) = **6,02 dB**. En general, PL(d) = PL(1 m) + 10·n·log10(d), con n = 2 en espacio libre.

   *Lo que medimos:* a **TX 20 dBm** el ajuste dio **n = 2,01 (6,0 dB por duplicación,
   σ = 4,9 dB, 20 puntos)** y en el **pasillo** n = 2,03 (6,1 dB): los dos coinciden con el
   espacio libre. A **TX 0 dBm** el ajuste dio n = 1,07 con σ = 6,9 dB, y no es confiable por tres
   razones físicas:
   - **Reflexión en el suelo (modelo de dos rayos):** con las placas a ≈ 1 m de altura, el
     radio de la primera zona de Fresnel es √(λd/4) ≈ 1,1 m a 40 m y 1,6 m a 80 m, así que la
     zona toca el suelo. La onda reflejada se suma o se resta según la distancia, y por eso
     hay huecos (10 m: −80/−85 dBm; 25 m: −78/−82) y picos (15–20 m: −68; 40 m: −74) que no
     siguen una recta.
   - **Sesgo de supervivencia:** el RSSI de `neighbor table` solo promedia las tramas que se
     recibieron. Cerca del límite, las tramas más débiles se pierden y no cuentan, y el promedio
     sale más alto de lo real. Por eso la curva se aplana justo donde falla el enlace (50 m: −80
     con 92 % de pérdida).
   - **Pocos puntos y mucha dispersión** cerca del umbral, donde cualquier movimiento pesa más.

   *Nivel absoluto:* Friis predice −40 dBm a 1 m con TX 0, y medimos −57/−56 dBm, ≈ 16 dB
   menos. La diferencia viene de las antenas PCB/cerámicas pequeñas (ganancia negativa), de la
   desadaptación de polarización y orientación, del cuerpo y la mano cerca de la antena y de las
   pérdidas de acople. A TX 20 la diferencia fue de ≈ 12 dB. La ganancia medida al pasar de
   0 a 20 dBm fue de **+18,4 dB en promedio** (rango 10–34 dB, 9 pares a la misma distancia),
   cercana a los 20 dB teóricos. La dispersión se explica porque los huecos de desvanecimiento
   no caen en el mismo punto en las dos corridas.

2. **El receptor decodifica señales cerca de −100 dBm. ¿Por qué hizo falta una señal mucho más
   fuerte para PER < 1 %? ¿Dónde quedan los decibeles que faltan?**
   La sensibilidad del datasheet (≈ −100 dBm) se mide con ruido térmico solamente, PER de 1 %,
   tramas cortas (el estándar usa 20 bytes de PSDU), un solo sentido y señal constante (sin
   desvanecimiento). Nuestro umbral práctico fue **≈ −78 dBm, unos 22 dB más arriba**. Esos
   22 dB se reparten así:

   | Pérdida de margen | ≈ dB | Evidencia |
   |---|---|---|
   | **Desvanecimiento por multitrayecto:** el RSSI promedio esconde caídas instantáneas | 8–10 | σ = 4,9–6,9 dB en los ajustes; huecos de 10–15 dB a 10 m y 25 m. Para cubrir 1 % de caídas se necesita ≈ 2σ. |
   | **Interferencia y ruido real:** lo que importa es la SINR, no la señal sola | 5–8 | Ráfagas Wi-Fi de −67 a −77 dBm en canales vecinos; pérdida de 1–2 % incluso a −68 dBm, que no depende de la distancia. |
   | **Tramas largas:** un ping de 64 B más cabeceras IPv6/6LoWPAN/MAC ≈ 100+ B, contra 20 B del estándar | 1–2 | La PER crece con los bits expuestos: PER ≈ 1 − (1 − BER)^bits. |
   | **Ida y vuelta:** un ping necesita que lleguen la solicitud y la respuesta | ≈ 1 | PER_ping ≈ 1 − (1 − p)², o sea casi 2p. |
   | **Sesgo del RSSI reportado** (solo tramas recibidas) | 1–3 | El RSSI reportado es más alto que el real cerca del límite (Q1). |

   Además, **la PER medida ya incluye retransmisiones**: el firmware usa hasta 15 reintentos
   MAC, así que un 1 % de pérdida de ping significa que la pérdida de tramas en el aire era mucho
   mayor. Por eso la transición es tan brusca: entre −78 y −85 dBm se pasa de "perfecto" a
   "inútil" en solo 7 dB.

3. *(Opcional)* **¿Cómo sobrevive un enlace 802.15.4 con Wi-Fi en la misma banda?**
   (i) **Elección de canal:** un canal de 802.15.4 ocupa 2 MHz y uno de Wi-Fi 20 MHz, así que se
   puede poner el 802.15.4 en los huecos o por encima del Wi-Fi 11 (canales 25/26), que es lo que
   hace ADR-001. (ii) **DSSS:** cada símbolo de 4 bits se envía como una secuencia de 32 chips,
   lo que da ≈ 9 dB de ganancia de procesamiento contra interferencia de banda estrecha.
   (iii) **CSMA-CA con CCA:** antes de transmitir, el nodo escucha y espera si el canal está
   ocupado; aprovecha los silencios del Wi-Fi, cuyo ciclo de trabajo no es 100 %. (iv) **ACK y
   retransmisiones:** una trama que choca con una ráfaga se reenvía. Esto explica por qué la
   pérdida residual con señal fuerte quedó en 1–2 % y no fue mayor.

### Lab 2 — Modelo a priori y valores medidos

> **Nota de honestidad:** igual que en el Lab 1, la columna de predicciones no se entregó
> antes del laboratorio. Presentamos un modelo simple, razonado *después* de medir y
> marcado como tal, junto a los valores medidos.

| Cantidad | Predicción (antes del lab) | Modelo (después) | Medido | Objetivo |
|---|---|---|---|---|
| RTT A→B, 1 salto (prom. de 20) | No registrada | ≈ RTT del Lab 1 (14 ms) | **15,5 ms** | — |
| RTT A→C, 2 saltos por B (prom. de 20) | No registrada | ≈ 2 × 1 salto (cada salto cruza el aire de ida y de vuelta) | **30,3 ms** | — |
| Costo del salto extra | No registrada | ≈ 1 RTT de 1 salto | **≈ 14,8 ms** | — |
| Tramas que envía B mientras A hace 20 pings a C | No registrada | 20 solicitudes + 20 respuestas = 40 | **40** (0 reintentos) | — |
| Recuperación tras la muerte del relay (3 corridas) | No registrada | Del orden de segundos si hay tráfico (fallo de ACK); ≈ 100 s sin tráfico | **9 / 9 / 9 s** | < 120 s |

**Lab 2:**

1. **¿Cómo cabe un encabezado IPv6 de 40 bytes en una trama de 127? ¿Qué IID puede
   reconstruir el receptor a partir del encabezado MAC, el de la RLOC o el de la ML-EID?**
   La trama 802.15.4 tiene 127 bytes, pero no todos son útiles: el encabezado MAC ocupa
   ≈ 9–21 B (según use direcciones cortas de 16 bits o extendidas de 64), la seguridad MAC de
   Thread agrega ≈ 6 B de encabezado auxiliar y 4 B de MIC, y la FCS 2 B. Quedan ≈ 90–100 B. La
   **compresión IPHC de 6LoWPAN (RFC 6282)** reemplaza el encabezado IPv6 por ≈ 2 B de
   control más solo lo que no se puede deducir: elimina la versión, el traffic class y el
   flow label; la longitud se deduce de la trama; el hop limit 64 cabe en 2 bits; el prefijo
   mesh-local sale de un **contexto** compartido; y **el IID se elimina cuando se puede
   reconstruir a partir de la dirección MAC**.
   - **Link-local:** su IID es el extaddr con el bit U/L invertido (lo verificamos en las 3
     placas, §4). Se reconstruye desde la dirección MAC extendida y no viaja.
   - **RLOC:** su IID es `0000:00ff:fe00:<RLOC16>`, y el RLOC16 **es la dirección MAC corta**
     de la trama. **El receptor lo reconstruye y no viaja.**
   - **ML-EID:** su IID es **aleatorio** y no está en el encabezado MAC, así que **viaja
     completo (8 B)**. Por eso la ML-EID cuesta más bytes por trama, aunque sea la correcta
     para las aplicaciones.

   En el mejor caso (direcciones derivables y contexto), el encabezado IPv6 baja de 40 B a
   ≈ 2–3 B. Con ML-EID de origen y destino, a ≈ 19 B. En malla de varios saltos se agrega
   además el encabezado mesh (≈ 5 B) para el reenvío. (No hicimos la Tarea F opcional de
   fragmentos, así que no medimos el tamaño máximo sin fragmentar.)

2. **¿Por qué la recuperación tomó segundos y no minutos? ¿Qué le avisó a A que B ya no
   estaba, y qué pasaría en un enlace sin tráfico?**
   **Lo detectó el tráfico mismo.** A enviaba un ping por segundo y cada trama hacia C salía
   unicast hacia su next hop B, pidiendo ACK. Con B desconectada nadie respondía: cada trama
   agotaba sus reintentos MAC, y después de varios fallos seguidos hacia el mismo vecino
   OpenThread invalida ese enlace y recalcula la ruta. Como existía el enlace directo A–C
   (LQ 1, costo 4, válido aunque peor que el costo 2 por B), A cambió a él. Pasaron **8 pings
   perdidos, ≈ 9 s**, en las tres corridas. Una evidencia de que no fue un *timeout* de
   anuncios: la fila de B siguió en la router table de A con **LQ Out 0 y Age 84–87 s**
   (`lab2_A.log` l. 1793 y 1923); su entrada todavía no había caducado, pero A ya no la usaba.
   **En un enlace sin tráfico** no hay ACKs que fallen. A solo se entera cuando dejan de
   llegar los anuncios MLE de B y la entrada caduca, del orden de 100 s o más. La SOP lo midió
   en ≈ 104 s con `ot thread stop`, porque la radio de B seguía mandando ACKs. Por eso los
   nodos que deben detectar fallas rápido necesitan tráfico periódico o *keep-alives*.

3. **¿Por qué la Tarea E necesita un enlace A–C *malo* y no *ninguno*? ¿Qué significa para
   el espaciamiento de nodos en el campo de Daniela?**
   Thread solo puede desviar el tráfico por un enlace que **ya existe** en la tabla. El
   enlace malo (LQ 1) no se usa mientras B vive, porque su costo 4 pierde contra el costo 2
   por B. Pero está establecido y listo, y por eso la recuperación toma segundos. Si no
   hubiera enlace A–C, al morir B la red quedaría **partida** y C inalcanzable. Lo vimos sin
   querer: cuando C reingresó con el filtro ya puesto, Thread no formó el enlace directo
   débil (`Link 0`, `lab2_A.log` l. 1512–1522). Con B caída en ese estado, C habría quedado
   aislada; tuvimos que formar primero el enlace bueno y degradarlo después. **Para el campo:**
   el espaciamiento no se fija por el alcance máximo sino por la **redundancia**. Cada nodo
   debe tener **al menos dos routers vecinos** con enlaces por encima del umbral útil del
   Lab 1 (≥ −78 dBm para el enlace principal y por encima de ≈ −85 dBm para el de respaldo).
   En la rejilla de 20 m (Lab 1), cada nodo tiene 4 vecinos a 20 m y 4 a 28 m: si cae uno,
   sobran caminos.

4. *(Opcional)* **¿Por qué las aplicaciones usan la ML-EID?** Porque la RLOC describe *dónde*
   está el nodo en la malla, no *quién* es. Lo observamos: al reingresar, B pasó del router ID
   60 (`0xf000`) al 48 (`0xc000`), y cualquier aplicación que hubiera guardado
   `…:ff:fe00:f000` habría perdido la válvula. Su ML-EID, en cambio, no depende de la
   topología. La de C no cambió después de reiniciarla (`lab2_C.log`, `ot ipaddr mleid`
   después del reingreso). No hicimos la prueba completa de hacer ping a la RLOC vieja.

### Lab 3 — Predicciones y valores medidos

> La columna de predicción la llena el equipo con los valores que escribió **antes** de
> medir. Si alguna no se registró, se deja "No registrada".

| Cantidad | Predicción (antes del lab) | Medido | Objetivo |
|---|---|---|---|
| Ping C → S, 1 salto (prom. de 10) | ____ | **12,0 ms** | — |
| GET `/env/temp` C → S (mediana de 10) | ____ | **18 ms** | < 200 ms |
| GET `/env/temp`: solicitud / respuesta | ____ | **15 B / 17 B** (CoAP) | una trama cada uno ✓ |
| Notificaciones Observe en 5 min (contra 300 GET a 1 Hz) | ____ | **30** (30 umbral, 0 heartbeat) | — |
| PUT CON a una válvula que se fue: tiempo hasta `ResponseTimeout` | ____ | **≈ 82 s** (RFC: 62–93 s) | — |
| RTT a una válvula dormida, poll de 5 s | ____ | **2 181 ms** prom. (máx. 4 410) | < 5 s |
| PUT recibidos dos veces por la válvula dormida (de 5) | ____ | **3** | — |

**Lab 3:**

1. **¿Por qué CoAP puede usar UDP donde HTTP necesita TCP? ¿Qué devuelve CON y qué sacrifica
   NON a propósito?**
   HTTP delega todo en TCP: orden, retransmisión, control de flujo y una conexión con
   handshake de 3 vías (y su cierre) antes de enviar un byte útil. Eso cuesta varios paquetes
   y mantener estado por conexión, que es inaceptable para un nodo con 127 B por trama que
   duerme. CoAP pone **en su propio encabezado de 4 B** lo poco que necesita: un **Message
   ID** para detectar duplicados y emparejar ACKs, un **token** para emparejar respuestas con
   solicitudes, y el **tipo de mensaje**. Así cada intercambio es una solicitud y una
   respuesta (2 paquetes) sobre UDP, sin conexión.
   **CON** devuelve la confiabilidad, pero solo donde se pide: el receptor tiene que
   confirmar, y el emisor retransmite con *backoff* exponencial (primera espera aleatoria de
   2–3 s, duplicándose, hasta 4 retransmisiones) y, si nada llega, lo declara fallido. Medimos
   **≈ 82 s** hasta `ResponseTimeout`, dentro de los 62–93 s que predice el RFC 7252 §4.8
   (2–3 s × (1 + 2 + 4 + 8 + 16) = 62–93 s). **NON** renuncia a todo eso a propósito: no hay
   ACK, ni reintento, ni aviso de fallo. La orden NON a la válvula ausente **desapareció sin
   que C imprimiera nada**. NON es correcto para lecturas que se repiten (si se pierde una
   notificación, la siguiente llega en segundos) y peligroso para órdenes.

2. **¿Por qué Observe ahorra batería frente a un GET cada 60 s? ¿Quién sabe cuándo cambió el
   valor y quién paga la radio?**
   Con sondeo, quien pregunta (el gateway) **no sabe** si el valor cambió, así que pregunta a
   ciegas. Cada GET despierta el receptor del nodo para recibir la pregunta y el transmisor
   para responder, aunque el valor sea el mismo: **paga el nodo, que es el que tiene
   batería**. Además, un cambio entre dos sondeos se ve hasta 60 s tarde. Con Observe, **quien
   sabe cuándo cambia el valor es el nodo** (tiene el sensor), así que transmite solo cuando
   hay algo que decir: notificación NON si se movió > 0,5 °C, o heartbeat CON cada 45 s para
   demostrar que sigue vivo. El nodo deja de recibir preguntas y transmite menos. En la
   Tarea C, con un sensor que oscila ±1 °C cada 60 s, hubo **30 notificaciones en 5 min
   contra 300 GET** de un sondeo a 1 Hz (10× menos). Comparado con un GET cada 60 s, Observe
   transmitió más, pero cada mensaje llevaba un cambio real y llegó **en el momento** del
   cambio. Con un valor estable (temperatura nocturna), Observe baja a **1 heartbeat cada 45 s
   sin ninguna solicitud entrante**: menos tráfico que el sondeo de 60 s y sin su latencia.

3. **¿Por qué la válvula dormida recibió el mismo PUT dos veces y por qué fue inofensivo?
   ¿Qué habría pasado con una orden "alternar válvula"?**
   C envió el PUT CON y esperó el ACK con un temporizador de **2–3 s**. Pero S estaba dormida
   y solo consulta a su padre (C) cada **5 s**. El mensaje esperó en la cola de C; si el
   temporizador vencía antes del siguiente poll, C **retransmitía** y quedaban **dos copias
   en cola**. En el poll siguiente, S recibió ambas, a 117 ms una de otra (`lab3_S.log`
   l. 190–191, 193–194, 195–196). Pasó en 3 de 5 órdenes; en las otras 2, el poll llegó antes
   de que venciera el temporizador. (El servidor CoAP de S no descartó la copia por Message ID,
   así que la procesó dos veces.) Fue **inofensivo porque PUT es idempotente y la carga es un
   estado absoluto**: "ponte en `{"v": 0}`" dos veces deja la válvula cerrada igual; S
   respondió `CLOSED, no change -> 2.04`. **Con "alternar"**, la segunda copia **habría
   deshecho la primera**: la válvula habría vuelto al estado anterior mientras el gateway
   recibía dos `2.04` y creía que la orden había funcionado. Es el caso de Daniela a las 06:00
   (riego que no ocurrió) o, peor, un riego que no se cierra. Por eso el contrato prohíbe
   órdenes relativas.

4. **¿Por qué CBOR y no un struct binario hecho a mano?**
   Un struct a mano (p. ej. 2 B de temperatura en centésimas) ahorraría 4 B, pero obliga a
   cliente y servidor a compartir un acuerdo **implícito** de orden de bytes, escala, signo,
   alineación y versión. Cualquier cambio (agregar humedad, cambiar la escala) rompe a todos
   los clientes en silencio, y un byte corrupto se lee como un número válido. CBOR es un
   **estándar autodescriptivo** (RFC 8949): cada dato lleva su tipo y su longitud
   (`A1` = mapa de 1, `61 74` = texto "t", `F9` = float16), así que un cliente nuevo puede
   ignorar claves que no conoce (`{"t":…, "h":…}` no rompe a quien solo lee `"t"`), y los
   errores de forma se detectan. El esquema se escribe en **CDDL** y es verificable. El costo
   es mínimo: **6 B** contra ~15 B de JSON `{"t":23.82}`, y se decodifica con librerías
   pequeñas en el nodo (zcbor, `CONFIG_ZCBOR=y`) y en el gateway (`cbor2` en Python, que usó
   el tablero). A cambio de 3–4 B por mensaje, el contrato es explícito, extensible y
   comprobable, lo que importa en una flota con firmware de distintas versiones.

### Lab 4 — Predicciones y valores medidos

> La columna de predicción la llena el equipo con lo que escribió **antes** de medir; si
> alguna no se registró, se deja "No registrada".

| Cantidad | Predicción | Medido | Objetivo |
|---|---|---|---|
| Resolución: el paso más pequeño entre dos lecturas | ____ | **0,0625 °C** | — |
| Ruido: dispersión en 1 min, sensor sin tocar | ____ | **σ entre muestras = 0,034 °C** (±1 paso); rango de 0,44 °C por deriva | — |
| Offset contra el termómetro de referencia | ____ | **No medido** (sin referencia disponible) | dentro de ±0,5 °C |
| Soplido: tiempo hasta la mitad de la subida | ____ | **≈ 6 s** (muestreo cada 2 s: ±2 s) | — |
| Tiempo hasta que un cliente ve un sensor perdido | ____ | **60 s** (60,1 y 60,9 s) | ≤ 60 s |
| Tiempo hasta que un cliente ve un nodo perdido | ____ | **≈ 83 s** (`ResponseTimeout`); 45 s si espera el heartbeat | — |
| Fallos de lectura, radio tranquila / ocupada | ____ | **0 % / 0 %** | < 5 % ocupada |

**Lab 4:**

1. **¿Por qué `/env/temp` responde 5.03 en vez del último valor que tiene? ¿Qué haría un valor
   viejo presentado como actual con las decisiones de Daniela?**
   Porque un número sin edad es una afirmación falsa: "la temperatura **es** 24,12 °C" cuando
   en realidad **fue** 24,12 °C hace un rato que nadie conoce. El contrato le pone fecha de
   vencimiento a cada valor: **Max-Age = 60 − edad**. Medimos cómo se agota (47 → 31 → 10 s) y,
   cuando ya no queda ninguna lectura de menos de 60 s, el nodo deja de afirmar y responde
   **5.03 Service Unavailable**, "no fresh reading", con Max-Age 10 para que el cliente
   reintente. En RFC 7252, 5.03 significa justo "el servidor no puede atender ahora". Con un
   valor viejo presentado como actual, Daniela decide sobre un dato que no existe: si la sonda
   se sale al mediodía con 24 °C y la tarde sube a 34 °C, el tablero sigue diciendo 24 °C, no se
   riega y el cultivo sufre estrés térmico. O al revés: una helada que el tablero no muestra. Es
   el caso de Edwin del martes. Un 5.03 es honesto: "no sé", y obliga a mirar la sonda.

2. **¿Cómo distingue un cliente "sensor muerto" de "nodo inalcanzable"? ¿Cuál necesita una
   respuesta del nodo y cuál aparece solo como silencio?**
   **Sensor muerto = el nodo responde, pero con un error.** El nodo sigue vivo y en la red, así
   que **contesta**: con el valor envejeciendo durante 60 s, después con **5.03** a cada GET y con
   una notificación 5.03 que **termina la observación**. Es una respuesta positiva de que algo
   falló *detrás* del nodo. Medido: 60 s. **Nodo inalcanzable = silencio.** Nadie responde: la
   observación no imprime nada (S intentó mandar heartbeats y fallaron con
   `Notification failed (-1)`, `lab4_S.log` l. 277–279). La única forma de
   saberlo es por **ausencia**: que falte el heartbeat esperado cada 45 s, o que un GET **CON**
   agote sus reintentos (`ResponseTimeout` a los ≈ 83 s). Un GET NON no lo detecta nunca. El
   5.03 **necesita** al nodo; el silencio es justamente su falta. Por eso el heartbeat CON de
   Observe es esencial: convierte un silencio indefinido en una alarma con plazo.

3. **¿Por qué una verificación de plausibilidad no puede detener un valor erróneo pero
   creíble?**
   Porque solo puede comparar el valor con lo que sabe el propio nodo: un rango físico
   (−40..85 °C) y la historia reciente (no saltar más de 5 °C en 10 s). Atrapó **90 °C** (fuera
   de rango) y **31,5 °C** (salto de +6,9 °C), pero **25,5 °C** cuando el aire estaba a ≈ 24,6 °C
   cae dentro de todo lo posible: es exactamente lo que diría un sensor sano en un día un poco más
   cálido. Se aceptó y C recibió la notificación (`notify T=25.50`, l. 249). Un sensor con un
   offset de +1 °C, un valor manipulado por un atacante o una sonda puesta al sol producen
   números igual de creíbles. Lo que sí podría atraparlo está **fuera** del nodo: **redundancia**
   (comparar con nodos vecinos o con una segunda sonda), **calibración** contra una referencia
   (el offset de la Tarea B), modelos que conozcan el comportamiento esperado de la parcela
   (pronóstico, ciclo diario) y, contra la manipulación intencional, **autenticación e
   integridad criptográfica** del dato (Lab 6). La plausibilidad atrapa lo imposible, no lo falso.

4. **¿Por qué una radio ocupada puede hacer fallar una lectura? Compare un sensor cuyo
   protocolo la CPU cronometra bit a bit con uno que tiene su propio hardware de bus.**
   El ESP32-C6 tiene **una sola CPU** de alto rendimiento, que atiende la radio 802.15.4, la pila
   OpenThread y la aplicación. Un **DHT11/DHT22** codifica cada bit en la **duración** de un pulso
   (≈ 26–28 µs para "0" y ≈ 70 µs para "1"), y el driver los mide por software. Si una
   interrupción de la radio (una trama que llega, un ACK, el estado de CSMA) ocupa la CPU unas
   decenas de µs en mitad de la lectura, el pulso se mide mal, el checksum falla y la lectura se
   pierde (por eso existe la opción `CONFIG_DHT_LOCK_IRQS`, a costa de bloquear la radio). En
   cambio, un sensor con **hardware de bus propio**, como el **BMP280 por I²C**, delega la
   temporización en el periférico, que funciona aunque la CPU esté ocupada. El **DS18B20** está en
   el medio: 1-Wire también es temporizado por software, pero cada ranura es corta (≈ 60 µs) y la
   mayor parte del tiempo (≈ 750 ms de conversión) la sonda trabaja sola sin la CPU. Nuestra
   medición lo confirma: **0 fallos con 10 pings por segundo** (1 200 pings, 75 lecturas; l.
   325–332). La comparación con DHT y BMP280 se completa con las filas de otros grupos en la tabla
   de la clase (§6.13).

---

### Labs 5–8 — Predicciones, modelo y valores medidos

> **Declaración:** en los Labs 5 a 8 el equipo **no entregó la columna de predicciones
> antes de medir**. La dejamos como **"No registrada"**, igual que en los Labs 1 y 2. La
> columna **"Modelo (escrito después de medir)"** es el cálculo de primeros principios que
> hicimos al redactar este DDR. Sirve para explicar los valores, pero **no es una
> predicción**.

**Lab 5**

| Cantidad | Predicción | Modelo (escrito después de medir) | Medido | Objetivo |
|---|---|---|---|---|
| RTT dentro de la malla, C → S | No registrada | Un salto como en el Lab 3: ≈ 12–17 ms | **13,3 ms** | 12,0 ms (Lab 3) ✅ |
| Wi-Fi, portátil → OTBR, ahorro activado | No registrada | El AP guarda los paquetes hasta el siguiente beacon (≈ 102 ms) o DTIM (×1–3): promedio ≈ 50–300 ms, con picos > 300 ms | **291,8 ms** (54–1 052 ms; 5 duplicados) | — |
| Wi-Fi, portátil → OTBR, ahorro desactivado | No registrada | Un salto 802.11 sin dormir: ≈ 3–10 ms | **9,0 ms** (7,7 ms en otra serie) | — |
| Portátil → S, `ping` | No registrada | Wi-Fi (≈ 9 ms) + reenvío en la S3 + UART Spinel + 1 salto de malla (≈ 13 ms) ≈ 25–40 ms | **mediana 38 ms**; promedio 115,6 ms | — |
| Portátil → S, CoAP GET | No registrada | El ping + el procesamiento del CoAP en S (≈ 2–6 ms) | **33 ms** (46 ms en una repetición) | < 200 ms ✅ |
| Latencia que agrega el OTBR | No registrada | (portátil → S) − (portátil → OTBR) ≈ 20–30 ms | **≈ 30 ms** con medianas; 106,6 ms con promedios | < 100 ms ✅ (medianas) |
| NAT64, S → 8.8.8.8 | No registrada | Malla + Wi-Fi + red celular del hotspot hasta un DNS público (≈ 40–100 ms) | **78,5 ms** | < 200 ms ✅ |
| OTBR apagado, C → S PUT | No registrada | Funciona: la ML-EID solo depende de la malla | **Funciona (`2.04`)** | Funciona ✅ |

**Lab 6**

| Cantidad | Predicción | Modelo (escrito después de medir) | Medido | Objetivo |
|---|---|---|---|---|
| CoAP sin cifrar, portátil → S | No registrada | Rechazado: el 5683 ya no existe | **Rechazado** | Rechazado ✅ |
| GET con la clave incorrecta | No registrada | Rechazado en silencio, por tiempo agotado | **Rechazado** (10 s) | Rechazado ✅ |
| Handshake, C → S | No registrada | 3 idas y vueltas × ≈ 25–35 ms en la malla ≈ 75–105 ms | **100 ms** | — |
| Handshake, portátil → S | No registrada | 3 idas y vueltas × ≈ 35–55 ms ≈ 105–165 ms | **164–165 ms** | < 3 s ✅ |
| GET en una sesión abierta | No registrada | Igual que sin cifrar + el cifrado (< 1 ms) | **36 ms** | ≈ Lab 5 (33–46 ms) ✅ |
| Bytes que agrega DTLS | No registrada | 13 (encabezado) + 8 (nonce) + 8 (etiqueta CCM-8) = 29 B | **29 B** | — |
| Clientes a la vez | No registrada | `MAX_SESSION_CONTEXTS = 4` | **4** | — |

**Lab 7**

| Cantidad | Predicción | Modelo (escrito después de medir) | Medido | Objetivo |
|---|---|---|---|---|
| Notificación de `/sys/health`, bytes de CoAP | No registrada | CBOR con 4 pares (≈ 30 B) + encabezado, token y opciones (≈ 13–15 B) | **45 B** (CBOR de 30 B) | — |
| Periodo de reporte | No registrada | Lo fija la detección de un nodo callado (< 3 min) | **60 s** | — |
| Radio activa por día para los reportes | No registrada | 1 440 × ≈ 9 ms | **≈ 13 s/día** (calculado, ADR-007) | — |
| Nodo callado → rojo | No registrada | Umbral de 150 s + refresco de 10 s | **No cronometrado** (rojo visto; ≤ 160 s por diseño) | < 3 min |
| Sonda con clave incorrecta → el contador lo muestra | No registrada | Hasta el siguiente reporte (≤ 60 s) + 10 s | **71 s** | — |
| Nodos en el tablero a la vez | No registrada | Todos los del equipo | **2 de 2** | Todos ✅ |

**Lab 8**

| Cantidad | Predicción | Modelo (escrito después de medir) | Medido | Objetivo |
|---|---|---|---|---|
| Arranque en frío → todos en verde | No registrada | Arranque del OTBR + Wi-Fi + reunión de los nodos (≤ 90 s) + registro del puente | **No realizado** | < 120 s |
| Apagón: el OTBR vuelve → todos en verde | No registrada | Reconexión de la S3 (≈ 20 s) + siguiente intento del puente (≤ 20 s) | **31 s y 40 s** | < 120 s ✅ |
| Válvula abierta, nodo aislado → válvula cerrada | No registrada | Tiempo de Thread para perder a los vecinos (≈ 2 min) + 30 s | **151–196 s** (30,6 s nuestros) | < 180 s (sin determinar) |
| Firmware colgado → el nodo vuelve al tablero | No registrada | 10 s de watchdog + reunión a la red + hasta 150 s de silencio en el puente | **≈ 97 s** (south) | < 120 s ✅ |
| Estrés: GET atendidos, latencia promedio | No registrada | 100 % (espaciados por debajo del límite) | **100 % / 167 ms** | ≥ 80 % ✅ |
| Ráfaga: el primer 4.29 llega en la petición | No registrada | Límite + 1 = 9 | **9** | 9 ✅ |
| Prueba nocturna: horas, reinicios no planeados | No registrada | — | **≈ 0,8 h / 0** (12 h no realizadas) | ≥ 12 h / 0 |

**Lab 5:**

1. **¿Por qué un anuncio de prefijo más SLAAC hacen que S sea alcanzable desde fuera, sin
   "magia" en el gateway?**
   Porque el ruteo IPv6 solo necesita dos cosas, y el OTBR las anuncia por separado a cada
   lado:
   - **Dentro de la malla**, el OTBR publica en el Network Data el prefijo
     **`fda3:d62e:1c20:1::/64` con las banderas `paros`** (*preferred*, *SLAAC*,
     *default route*, *on-mesh*, *stable*). S lo recibe como cualquier otro dato de la red y
     **se arma su propia dirección** con SLAAC (RFC 4862): ese prefijo más su identificador de
     interfaz, `…78b8:3ff3:d604:f49f`. Antes de que la S3 tuviera Wi-Fi, el Network Data
     estaba vacío y S tenía 3 direcciones; después, 4.
   - **En el Wi-Fi**, el OTBR manda Router Advertisements con una **Route Information Option**
     (RFC 4191): "para llegar a `fda3:d62e:1c20:1::/64`, pasa por mí". El kernel del portátil
     instaló esa ruta solo (`proto ra`, via `fe80::d605:92ff:fe7b:3028`).

   Con eso, un paquete del portátil sale hacia el OTBR, que lo reenvía por la radio a S como
   cualquier router IPv6. No hay NAT ni traducción ni tabla de puertos: **es enrutamiento
   normal**. La "magia" es solo que cada lado sabe que el otro existe.

2. **¿Por qué hace falta NAT64 si Thread es IPv6?**
   Porque **el resto de Internet todavía no es solo IPv6**. Los nodos tienen solo
   direcciones IPv6, pero muchos servicios (y el hotspot, que da a la S3 una IPv4 privada
   `10.227.100.62` detrás de un NAT del operador) solo se alcanzan por IPv4. NAT64 (RFC 6146)
   en el OTBR traduce: S escribe la IPv4 dentro de un prefijo `/96` reservado
   (`fda3:d62e:1c20:2::/96` + `08 08 08 08` = `fda3:d62e:1c20:2::808:808`, RFC 6052), y el
   OTBR cambia la cabecera IPv6 por una IPv4 con su propia dirección y lleva la cuenta de los
   puertos para la respuesta. Así un nodo **IPv6-only** alcanzó 8.8.8.8 en 78,5 ms sin
   pila IPv4.

3. **¿Por qué los bytes de `/env/temp` son iguales a los dos lados del OTBR?**
   Porque el OTBR trabaja en la **capa de red** y no toca la carga útil. Cambia lo que está
   debajo de IP (802.15.4 ↔ 802.11, 6LoWPAN comprimido ↔ IPv6 completo), pero el UDP y el
   CoAP con su CBOR viajan tal cual. El celular mostró `a16174f94ea4` y S envió
   `a16174f94ea4`. Esta es la clave de la arquitectura: el contrato de la API vive **de
   punta a punta** entre el cliente y el nodo, así que cambiar o duplicar el gateway no
   rompe a ningún cliente. Por la misma razón, en el Lab 6, el OTBR puede reenviar DTLS sin
   conocer la clave.

4. **¿Por qué un gateway enchufado a la red eléctrica debe apagar el ahorro de energía del
   Wi-Fi, si un nodo a batería haría lo contrario?**
   Con el ahorro activado, la S3 duerme entre beacons y el AP le guarda los paquetes. Cada
   paquete hacia la malla espera hasta 100–300 ms (medido: **291,8 ms** promedio, picos de
   1 s y 5 duplicados) contra **9 ms** sin ahorro. El OTBR es el **cuello por el que pasa
   todo** el tráfico de la finca, así que su latencia se suma a cada lectura y a cada orden.
   Y como está enchufado, los ≈ 100 mA que ahorra no valen nada. Para un nodo a pilas la
   cuenta es al revés: la energía es su vida útil (ADR-004) y unos segundos de latencia son
   aceptables. **La energía se ahorra donde escasea y la latencia, donde se acumula.**

**Lab 6:**

1. **¿Por qué DTLS y no TLS para CoAP?**
   Porque CoAP va sobre **UDP** y TLS necesita **TCP**. TLS supone un flujo ordenado y
   confiable: si se pierde un registro, TCP lo retransmite y bloquea los siguientes. Sobre una
   malla con pérdidas y tramas de 127 B, eso agrega handshake de TCP, retransmisiones a ciegas
   y bloqueos. DTLS (RFC 6347) mantiene el modelo de datagramas:
   - cada registro lleva **época y número de secuencia explícitos** (por eso hay 8 B de
     nonce) y se descifra solo, aunque se haya perdido el anterior;
   - tiene una **ventana anti-replay** en vez de exigir orden;
   - **retransmite sus propios vuelos del handshake** con temporizadores;
   - agrega la **cookie** (HelloVerifyRequest) para que nadie use al nodo como amplificador
     con IPs falsas.

   Lo medimos: 6 vuelos, 3 idas y vueltas, y todo cabe en los datagramas que CoAP ya usaba.

2. **¿Por qué una sola etiqueta AEAD da confidencialidad e integridad?**
   AES-CCM es un modo **AEAD** (*authenticated encryption with associated data*): en una sola
   operación con la clave de la sesión
   - **cifra** el texto con AES en modo contador (confidencialidad);
   - calcula un **CBC-MAC** sobre el texto y sobre los datos asociados del registro (tipo,
     versión, época, secuencia, longitud), que se manda como etiqueta de 8 B (integridad y
     autenticidad).

   Quien no tenga la clave no puede leer el contenido ni producir una etiqueta válida. Si se
   cambia un solo bit del registro o de su encabezado, la etiqueta no coincide y el registro
   se **descarta antes de entregarlo a CoAP**. Una etiqueta, dos garantías, y solo 8 B de
   costo de los 29 B.

3. **¿Por qué lo que detiene la apertura falsificada es la autenticación y no el cifrado?**
   Porque el cifrado solo oculta. Un `PUT /act/valve 1` tiene un formato conocido (y además
   es idempotente), así que un atacante no necesita **leer** nada para intentar falsificarlo:
   le basta con **inyectar** un mensaje que el nodo acepte, o repetir uno capturado. Lo que
   lo impide es que el nodo **solo procesa registros de una sesión cuyo handshake probó que el
   otro extremo conoce la PSK** (el Finished con MAC) y cuya etiqueta y número de secuencia
   son válidos. Un cifrado sin autenticación (AES-CTR solo) dejaría cambiar bits a ciegas
   (`0` ↔ `1` en la posición conocida del payload) y repetir mensajes viejos. Lo vimos en el
   banco: con la clave falsa, el nodo ni siquiera llegó a registrar la petición.

4. **¿Por qué una clave incorrecta produce silencio y no un mensaje de error?**
   Porque responder ayudaría al atacante y no a nosotros. En DTLS PSK el servidor descubre
   que la clave no coincide al **fallar la verificación del Finished**, y ese registro no
   puede autenticarse. El RFC 6347 permite descartar en silencio los registros inválidos.
   Hacerlo tiene tres ventajas:
   - **no le confirma al atacante** qué falló (no hay un "oráculo" de claves para probar
     variantes);
   - **no gasta radio ni batería** de un nodo de 2 AA en contestarle a un extraño;
   - **no sirve para amplificar** tráfico hacia una IP falsificada.

   El costo lo paga el cliente legítimo mal configurado, que solo ve un tiempo agotado
   (10 s). Por eso el Lab 7 agrega `hsfail` al reporte de salud: el silencio hacia fuera se
   vuelve visible para el operador.

**Lab 7:**

1. **¿Por qué la telemetría no es dato del negocio? Audiencia, cadencia, costo.**
   - **Audiencia:** el dato del negocio (`/env/temp`) es para Daniela y su regla de riego. La
     telemetría (`/sys/health`) es para **quien opera** la flota: Edwin decide si manda una
     cuadrilla, Gustavo si el producto cumple el SLA. Al agricultor no le dice nada un
     `rssi: -41` ni un `hsfail: 4`.
   - **Cadencia:** la temperatura se reporta **cuando cambia** (umbral, Observe) y su valor
     está en la diferencia. La salud se reporta **a ritmo fijo** (60 s), porque su valor está
     en la **regularidad**: un reporte que falta ya es información.
   - **Costo:** cada byte de telemetría compite con la batería que el negocio vende como
     "10 meses". Por eso va en un recurso aparte, con el mínimo de campos (4) y en CBOR
     (30 B), ≈ 13 s de radio al día, y nunca a costa de engordar cada notificación de
     temperatura.

2. **¿Por qué un broker y no que cada celular alcance cada nodo por IPv6?**
   - **Escala y energía:** con N teléfonos y M nodos serían N × M sesiones DTLS, y un nodo
     solo admite **4** (Lab 6) y 4 observadores (Lab 7). Con el puente, cada nodo atiende
     **una** sesión y un par de observaciones, sin importar cuántas personas miren.
   - **Desacople:** los suscriptores se conectan al broker, sin conocer direcciones ni
     claves de nodos; el broker guarda el último valor y la historia (InfluxDB) aunque el nodo
     duerma.
   - **Seguridad:** la PSK queda en un solo lugar (el puente) y no en cada celular, y el
     acceso de las personas se gestiona en el broker o en Grafana.
   - **Alcance:** la malla tiene direcciones ULA que no son alcanzables desde Internet; el
     broker sí puede estar en la nube.

3. **¿Por qué el silencio es la señal más difícil de leer?**
   Porque **no trae información sobre su causa**. Un nodo callado puede tener la batería
   muerta, el firmware colgado, interferencia, el nodo robado o destruido, ser un nodo
   dormido entre polls, o ser el **camino** el que falló: su padre, el OTBR, el Wi-Fi, el
   puente o el broker. Y el silencio solo se detecta **esperando**: hay que elegir un plazo
   (150 s) que es a la vez una demora y un riesgo de falsa alarma.

   El tablero sí distingue algunas causas:
   - **un nodo rojo con los demás verdes** = el nodo o su enlace;
   - **todos rojos a la vez** = infraestructura (lo vimos el 15-dic a las 17:47 con el
     puente caído);
   - **batería baja antes del silencio** = pila;
   - **RSSI que cae antes del silencio** = enlace o interferencia;
   - **`hsfail` que sube** = alguien probando claves.

   Una **señal extra** separaría dos causas más: el **motivo del último reinicio** (`rst`:
   watchdog contra encendido) y un **contador de reinicios** en `/sys/health`. Con ellos, un
   nodo que vuelve se distingue de "se colgó y el watchdog lo salvó" o de "perdió la
   alimentación". Un contador de padres perdidos separaría "se cayó el nodo" de "se cayó su
   router".

**Lab 8:**

1. **¿Por qué la válvula falla cerrada?**
   Porque **los dos errores no cuestan lo mismo**. Una válvula cerrada por error retrasa un
   riego: el cultivo tolera horas y la siguiente orden lo corrige. Una válvula abierta sin
   supervisión **inunda**, gasta agua (lo que GreenField promete ahorrar), lava nutrientes
   y daña raíces y caminos, y nadie se entera hasta que alguien pasa. Cuando el nodo pierde a
   todos sus vecinos no puede recibir un "cierra", así que el único estado que se puede
   sostener solo es el cerrado: **30,6 s después** de quedar aislado, el log dice
   `FAILSAFE … closing it`. Además, al arrancar la válvula inicia cerrada (`valve_open`
   empieza en 0) y nunca restaura un OPEN guardado (diseño del Lab 3).

2. **¿Por qué la disponibilidad es una propiedad del negocio?**
   Porque GreenField no vende placas: vende **riego que funciona sin que nadie vaya al
   campo**.
   - **Cada recuperación que exige una mano es una visita en camioneta**: horas de una
     cuadrilla, combustible y un cliente molesto. Con 200 nodos, un reinicio manual al mes
     por nodo son 200 visitas.
   - **En un modelo de servicio**, la disponibilidad se escribe en un **SLA** y su
     incumplimiento se paga.
   - Por eso los simulacros miden **segundos hasta el verde sin tocar nada**: 31–40 s tras un
     apagón, ≈ 97 s tras un firmware colgado, 0 reinicios bajo inundación.

   Ese número es el que decide el precio del servicio y el margen, no una cifra técnica
   aislada.

3. **¿Por qué "ninguna función nueva" es una función en la última semana?**
   Porque lo que se entrega es **confianza** y no código. Cada función nueva:
   - es código sin probar en el campo;
   - cambia el binario que los simulacros validaron;
   - reinicia el conteo de la prueba nocturna.

   Congelar v1.0.0 permite que las pruebas digan algo sobre **lo que se va a instalar**: un
   mismo hash, una misma versión en `/sys/health`. El trabajo de la última semana fue cerrar
   puertas (límite de tasa, watchdog, válvula a prueba de fallos, la clave fuera de git) y
   medir. Aun así, nuestro banco mostró por qué importa: **S y C salieron de dos versiones de
   Zephyr**. Mismo código y distinto binario es exactamente el tipo de diferencia que un
   congelamiento debe eliminar (ADR-008).

---

## 6. Líneas base de desempeño

| Métrica | Objetivo | Medido | Estado |
|---|---|---|---|
| Lab 1: Alcance máximo | > 20 m | **> 80 m** a TX 20 dBm (PER ≤ 2 %, RSSI ≥ −72 dBm, limitado por el espacio); **40 m** a TX 0 dBm (falla a 50 m) | [x] Pass |
| Lab 2: Tiempo de recuperación | < 120 s | **9 s** (3 corridas: 9 / 9 / 9 s; 8 pings perdidos por caída) | [x] Pass |
| Lab 3: Latencia CoAP | < 200 ms | **18 ms** (mediana de 10 GET; ping 12 ms) | [x] Pass |
| Lab 3: Latencia de sondeo (periodo 5 s) | < 5 s | **2,2 s** prom. / 4,4 s máx. (10 pings a la válvula dormida) | [x] Pass |
| Lab 4: Tiempo para detectar un sensor perdido | ≤ 60 s | **60 s** (60,1 s y 60,9 s desde la última lectura buena hasta el 5.03) | [x] Pass |
| Lab 4: Fallas de lectura con radio ocupada | < 5 % | **0,0 %** (75 lecturas con 10 pings/s; tranquila: 0,0 % en 64) | [x] Pass |
| Lab 5: Latencia agregada por OTBR | < 100 ms | **≈ 30 ms** con medianas (38,0 − 8,2); 106,6 ms con promedios, dominados por 3 ráfagas del Wi-Fi (§6.15) | [x] Pass (medianas) |
| Lab 5: RTT NAT64 | < 200 ms | **78,5 ms** (54 / 106 ms, S → 8.8.8.8) | [x] Pass |
| Lab 5: CoAP portátil → S | < 200 ms | **33 ms** de mediana (46 ms en una repetición) | [x] Pass |
| Lab 6: Tiempo DTLS | < 3 s | **0,165 s** portátil → S (6 vuelos); 0,100 s dentro de la malla | [x] Pass |
| Lab 6: Bytes por registro DTLS | — | **29 B** (13 + 8 + 8) | — |
| Lab 7: Nodo callado → rojo | < 3 min | **No cronometrado** (rojo observado; ≤ 160 s por diseño) | [ ] Sin medir |
| Lab 7: Periodo de reporte | — | **60 s** (≈ 13 s de radio al día) | — |
| Lab 7: Sonda con clave incorrecta → visible | — | **71 s** | — |
| Lab 8: Arranque en frío | < 120 s | **No realizado** | [ ] Pendiente |
| Lab 8: Apagón del OTBR → todos en verde | < 120 s | **31 s / 40 s** | [x] Pass |
| Lab 8: Firmware colgado → de vuelta en el tablero | < 120 s | **≈ 97 s** (south, watchdog); north tras RST ≈ 135 s | [x] Pass (watchdog) |
| Lab 8: Válvula aislada → cerrada | < 180 s | **151–196 s** (30,6 s propios) | [ ] Sin determinar |
| Lab 8: Estrés (20 GET espaciados) | ≥ 80 % | **100 % / 167 ms** | [x] Pass |
| Lab 8: Ráfaga → primer 4.29 | límite + 1 | **petición 9** | [x] Pass |
| Lab 8: Prueba nocturna | ≥ 12 h / 0 reinicios | **≈ 0,8 h / 0** (12 h no realizadas) | [ ] Pendiente |

Latencia de referencia del Lab 1: RTT de ping de un salto = **14,0 ms** de mediana (promedios
de 13,97–19,4 ms), con picos de 81–139 ms cuando hay retransmisiones cerca del límite.

### 6.1 Convenciones de las tablas

- **RSSI A→B** = señal transmitida por A y medida en B (columna Avg RSSI de la `neighbor
  table` de B); **RSSI B→A** = la medida en A.
- **PER A→B** = pérdida de los 100 pings enviados por A (resumen en la consola de A).
- **LQ** = Link Quality de entrada (3 = mejor). "—" = la tabla no se leyó en ese punto.
- Intervalo de confianza de 95 % (Wilson) para k/100: 0 → [0; 3,7] %, 1 → [0,2; 5,4] %,
  2 → [0,6; 7,0] %, 3 → [1,0; 8,5] %, 7 → [3,4; 13,7] %. **Por eso 1 % y 2 % no se pueden
  distinguir con 100 pings.**

### 6.2 TX 0 dBm — Patio abierto, canal 25, serie 2 (oficial)

| Distancia (m) | RSSI A→B (dBm) | RSSI B→A (dBm) | LQ (B/A) | PER A→B | PER B→A | Resumen de ping A (línea) | Resumen de ping B (línea) |
|---|---|---|---|---|---|---|---|
| 1 | — | — | — | 0 % | 0 % | `100 tx, 100 rx, 0%, 14/14.0/15 ms` (772) | `100 tx, 100 rx, 0%, 14/14.03/19 ms` (728) |
| 10 | −80 | −80 | 2/2 | 3 % | 7 % | `100 tx, 97 rx, 3%, avg 14.938, max 81 ms` (872) | `100 tx, 93 rx, 7%, avg 15.881, max 87 ms` (826) |
| 15 | −70 | −68 | 3/3 | 2 % | 1 % | `100 tx, 98 rx, 2%, avg 13.969, max 14 ms` (978) | `100 tx, 99 rx, 1%, avg 14.818, max 75 ms` (936) |
| 20 | −70 | −68 | 3/3 | 2 % | 0 % | `100 tx, 98 rx, 2%, avg 15.193, max 118 ms` (1087) | `100 tx, 100 rx, 0%, avg 16.22, max 117 ms` (1047) |
| 25 | −82 | −78 | 2/2 | 2 % | 7 % | `100 tx, 98 rx, 2%, avg 14.734, max 30 ms` (1194) | `100 tx, 93 rx, 7%, avg 15.946, max 61 ms` (1151) |
| 30 | −83 | −79 | 2/3 | 0 % | 1 % | `100 tx, 100 rx, 0%, avg 14.14, max 19 ms` (1305) | `100 tx, 99 rx, 1%, avg 15.858, max 106 ms` (1261) |
| 40 | — | −74 | —/3 | 1 % | 1 % | `100 tx, 99 rx, 1%, avg 14.232, max 20 ms` (1415) | `100 tx, 99 rx, 1%, avg 14.858, max 29 ms` (1371) |
| **50** | −83 | −80 | 2/2 | **92 %** | **43 %** | `100 tx, 8 rx, 92%, avg 18.25, max 37 ms` (1434) | `100 tx, 57 rx, 43%, avg 19.157, max 138 ms` (1433) |

Las líneas corresponden a `lab1/logs/dia2_patio_ch25_TX0_placaA.log` y `…_placaB.log`.
Se detuvo en 50 m porque la PER pasó del 10 %.

### 6.3 TX 20 dBm — Patio abierto, canal 25 (oficial)

| Distancia (m) | RSSI A→B (dBm) | RSSI B→A (dBm) | LQ | PER A→B | PER B→A | Resumen de ping A (línea) | Resumen de ping B (línea) |
|---|---|---|---|---|---|---|---|
| 1 | −30 | −34 | 3/3 | 0 % | 0 % | `100 rx, 0%, 14/14.01/15 ms` (125) | `100 rx, 0%, avg 13.99, max 14 ms` (125) |
| 2 | −40 | −46 | 3/3 | 0 % | 0 % | `100 rx, 0%, avg 14.0, max 15 ms` (236) | `100 rx, 0%, avg 13.99, max 15 ms` (236) |
| 5 | −37 | −42 | 3/3 | 1 % | 0 % | `99 rx, 1%, avg 13.979, max 14 ms` (342) | `100 rx, 0%, avg 13.99, max 14 ms` (347) |
| 10 | −46 | −51 | 3/3 | 0 % | 0 % | `100 rx, 0%, avg 13.99, max 15 ms` (452) | `100 rx, 0%, avg 14.0, max 15 ms` (458) |
| 20 | −51 | −57 | 3/3 | 0 % | 0 % | `100 rx, 0%, avg 13.99, max 15 ms` (563) | `100 rx, 0%, avg 13.99, max 14 ms` (569) |
| 30 | −68 | −69 | 3/3 | 0 % | 0 % | `100 rx, 0%, avg 13.99, max 15 ms` (662) | `100 rx, 0%, avg 14.09, max 25 ms` (680) |
| 40 | −58 | −62 | 3/3 | 0 % | 0 % | `100 rx, 0%, avg 14.25, max 37 ms` (773) | `100 rx, 0%, avg 13.99, max 15 ms` (791) |
| 50 | −63 | −64 | 3/3 | 1 % | 0 % | `99 rx, 1%, avg 14.04, max 19 ms` (883) | `100 rx, 0%, avg 13.98, max 14 ms` (902) |
| 60 | −71 | −72 | 3/3 | 2 % | 1 % | `98 rx, 2%, avg 15.714, max 126 ms` (992) | `99 rx, 1%, avg 14.101, max 19 ms` (1012) |
| 80 | −69 | −71 | 3/3 | 1 % | 2 % | `99 rx, 1%, avg 14.878, max 50 ms` (1102) | `98 rx, 2%, avg 15.132, max 113 ms` (1121) |

Todas las corridas son de 100 pings de 64 B. El punto de 30 m, más débil que el de 40 m, es otra
vez un hueco de dos rayos. La diferencia entre direcciones fue siempre ≤ 6 dB (menor que los
10 dB del criterio de la guía), y la señal medida en B fue sistemáticamente 1–6 dB más fuerte:
las dos placas tienen hardware y antena distintos (QFN40 contra Super Mini QFN32).

![Pérdida de paquetes vs distancia](lab1/per_vs_distancia.png)

### 6.4 Anomalía documentada — TX 0 dBm, serie 1 (mismo patio)

| Distancia (m) | RSSI A→B | RSSI B→A | PER A→B | PER B→A |
|---|---|---|---|---|
| 1 | −56 | −57 | 1 % | 0 % |
| 2 | −69 | −67 | 1 % | 0 % |
| 5 | −79 | −74 | 0 % | 3 % |
| 10 | −89 | −85 | **87 % → 73 %** (repetida) | **20 %** |

La serie 1 se degradó mucho antes que la serie 2 en el mismo lugar (10 m: −85/−89 dBm, contra
−80 en la serie 2). No encontramos una causa que podamos demostrar; lo más probable es que fuera
la posición u orientación de las placas o de la persona que las sostenía. La conservamos porque
muestra, a TX 0, lo mismo que la tabla 6.2: **unos pocos dB de geometría deciden entre un enlace
perfecto y uno inútil.** No la usamos para fijar el alcance; sí entra en el ajuste de RSSI.

### 6.5 Complementario — Día 1, pasillo con obstáculos, canal 20, TX 0 dBm

| Distancia (m) | Avg RSSI en A (dBm) | LQ | PER A→B |
|---|---|---|---|
| 1 | −52 | 3 | 0 % |
| 2 | −62 | 3 | 1 % |
| 5 | −62 | 3 | 0 % |
| 10 | −70 | 3 | 1 % |
| 20 | −82 | 2 | 1 % |

Solo se usan los datos de A. En el log de B del día 1 los marcadores de distancia quedaron
corridos una posición respecto a los de A, así que esas filas no se pueden asociar con certeza a
una distancia y las descartamos. Por eso el día 2 repetimos todo con un protocolo estricto de
cuatro pasos (marcador → ping A → ping B → neighbor table en ambas). El pasillo dio n = 2,03 y
20 m a −82 dBm. **A 20 m el pasillo con obstáculos dio −82 dBm contra −68 dBm del patio** (TX 0, medido en A):
≈ 14 dB de diferencia en un solo punto. Esto indica que los obstáculos pueden costar más de
10 dB, y respalda que el margen de vegetación asumido para Samuel no es exagerado.

### 6.6 Problemas encontrados (lecciones de operación)

| Problema | Causa | Solución |
|---|---|---|
| La radio no arranca después de reiniciar o de abrir el monitor | `CONFIG_OPENTHREAD_MANUAL_START=y`; abrir `west espressif monitor` reinicia la placa | `ot ifconfig up` + `ot thread start` después de cada reinicio; volver a configurar `txpower`. |
| `txpower` volvió al valor por defecto cuando se descargó el PC de B | El valor no se guarda en NVS | Verificar con `ot txpower` antes de cada serie (agregado a la tarjeta de Edwin). |
| El extaddr cambió entre días; el RLOC16 de B cambió (`f800` → `6c00`) | El extaddr es aleatorio por `factoryreset`; el RLOC16 depende del rol y de la red | Identificar las placas por EUI-64. |
| Doble `dataset init new/commit` en A → `detached` | Se crearon dos datasets seguidos | Esperar a que A sea `leader` antes de exportar el dataset. |
| `Error 6: Parse` al pegar el prefijo | Confusión entre `l` (ele) y `1` en `1fa6` | Copiar y pegar el dataset hexadecimal; no escribirlo a mano. |
| Avisos de flash al flashear la Super Mini | La placa tiene 4 MB integrados y el board target asume otra configuración | No afectan el funcionamiento; se documentan. |
| Líneas perdidas al pegar varias en `script` | `script` arranca una subshell nueva | Ejecutar `script -f archivo.log` solo, y después los demás comandos. |

### 6.7 Lab 2 — Dos saltos y prueba del tractor

**Tarea D: 1 salto contra 2 saltos** (20 pings de 64 B por ML-EID, uno a la vez, desde A):

| Camino | Saltos | RTT mín / prom / máx (ms) | Pérdida | Línea en `lab2_A.log` |
|---|---|---|---|---|
| A → C directo (sin filtros, referencia) | 1 | 15 / 15,85 / 22 | 0 % | 1202 |
| A → B | 1 | 15 / 15,50 / 17 | 0 % | 1257 |
| A → C por B (con filtros) | 2 | 30 / 30,25 / 32 | 0 % | 1280 (repetición 30 / 30,55 / 32, l. 1234) |
| Lab 1, A → B (1 m, TX 0, día 2) | 1 | 14 / 14,0 / 15 | 0 % | `lab1/…TX0_placaA.log` l. 772 |
| A → C por B, 200 pings (estabilidad) | 2 | 30 / 30,96 / 32 | 0,5 % (199/200) | 1482 |

Los dos primeros pings a cada ML-EID nueva se perdieron (`lab2_A.log` l. 1176 y 1179). Es la
**consulta de dirección** (address query) que hace A para saber dónde vive esa ML-EID, no una
pérdida de radio. Por eso medimos después de un ping de calentamiento.

**Prueba de relay (contadores MAC de B, `lab2_B.log`):**

| Momento | TxUnicast | TxAcked | TxRetry | RxUnicast | Línea |
|---|---|---|---|---|---|
| Sin filtros (A→C directo) | **0** | 0 | 0 | 0 | 146 |
| Con filtros (A→C por B) | **40** | 40 | 0 | 40 | 184 |

**Costo de los enlaces en la router table de A con filtros** (`lab2_A.log` l. 1209): C tiene
`LQ In 1 / LQ Out 1` → costo directo 4 (LQ 1 = 4, LQ 2 = 2, LQ 3 = 1). Por B: enlace A–B
LQ 3 (costo 1) + Path Cost que anuncia B hacia C (1) = **2 < 4**, así que **Next Hop = 60 (B)**.

**Tarea E: prueba del tractor** (A hace 120 pings a C, 1 por segundo; se desconecta el USB
de B después de ≈ 12–16 respuestas). Calculado con `lab2/scripts/tractor.py` sobre el log de A:

| Corrida | Última respuesta antes del corte | Primera respuesta después | Pings perdidos por la caída | **Recuperación** | Total recibido | RTT antes → después | Ruta después | Líneas |
|---|---|---|---|---|---|---|---|---|
| 1 | seq 499 | seq 508 | 8 | **9 s** | 111/120 | 31 → 16 ms | Directo A→C (Next Hop 63, LQ 1/1) | 1547–1662 |
| 2 | seq 614 | seq 623 | 8 | **9 s** | 111/120 | 31 → 16 ms | Directo A→C (Next Hop 63, LQ 1/1) | 1676–1793 |
| 3 | seq 735 | seq 744 | 8 | **9 s** | 112/120 | 31 → 16 ms | Directo A→C (Next Hop 63, LQ 1/1) | 1809–1925 |

Las demás pérdidas (1 o 2 por corrida, separadas de la caída) son pings sueltos sobre el
enlace débil LQ 1. La caída del RTT de ≈ 31 a ≈ 16 ms confirma que después del corte el
tráfico va en **un salto** por el enlace de respaldo. Cuando B se reconectó, la ruta volvió a
pasar por ella (fila de C con **Next Hop 60**, y luego **48** con el nuevo ID de B,
`lab2_A.log` l. 1669 y 1803).

![RTT durante la prueba del tractor](lab2/tractor_rtt.png)

**Corrida invalidada (documentada):** en el primer intento se desconectó **C** por error en
lugar de B (`lab2_A.log` l. 1497–1507: 188 de 200 pings perdidos, C con `Link 0` y Age 76 s,
B todavía viva). No se cuenta. Al reconectar C con su filtro ya puesto, el enlace directo A–C
débil no se formó (`Link 0`, l. 1512–1522). Para recuperarlo hubo que quitar los filtros,
dejar que el enlace se formara con LQ 3 y volver a aplicarlos (l. 1525–1542). Esto alimenta la
Q3.

### 6.8 Lab 2 — Problemas encontrados

| Problema | Causa | Solución |
|---|---|---|
| `Could not open /dev/ttyXXX` | Se copió el puerto de ejemplo literal | Ver el puerto real con `ls /dev/ttyACM*` |
| No aparecía `uart:~$` en una DevKit conectada por USB | Sin `usb_console`, la consola de Zephyr sale por la UART, no por el USB nativo | Compilar **todas** las placas con `usb_console.conf/.overlay` cuando se conectan por USB-Serial/JTAG |
| Se desconectó la placa equivocada en la prueba del tractor | Tres placas iguales en el escritorio | Rotular las placas; desconectar solo la Super Mini (B) |
| El enlace débil A–C no se volvió a formar después de reiniciar C | Thread no establece enlaces nuevos entre routers con calidad tan baja; el filtro se aplicó antes de que existiera el enlace | Formar el enlace sin filtro y degradarlo después |
| Se perdió el filtro MAC de C | `ot macfilter` no se guarda al reiniciar | Volver a aplicarlo y verificar con `ot macfilter rss` |
| El monitor de B se cortaba al desconectarla | Es esperado | `idf_monitor` espera y se reconecta solo cuando vuelve la placa |

### 6.9 Lab 3 — CoAP: latencia y presupuesto de bytes

**Tarea B: RTT** (C → S, 1 salto, ambas despiertas, TX +20 dBm):

| Medición | Mín / prom (mediana) / máx | Línea |
|---|---|---|
| `ot ping` 16 B × 10 | 11 / 12,0 / 13 ms, 0 % pérdida | `lab3_C.log` l. 122 |
| GET `/env/temp` × 10 (`tools/coap_client.py --serial`) | 18 / **18** / 19 ms, 10/10 | `lab3_C.log` l. 139–150 |

**Lo que agrega el servidor CoAP: ≤ 6 ms.** La SOP aclara que el RTT del script incluye la
línea serial entre el PC y C (el comando sale por USB hacia el shell y la respuesta vuelve
igual), mientras que `ot ping` se mide dentro de C. Así que los 6 ms son una **cota
superior**: parte es el transporte serial y el resto es el procesamiento CoAP en S (analizar
opciones, codificar el CBOR, armar la respuesta). Ambos están muy por debajo del objetivo de
200 ms. El primer GET a la ML-EID de S dio `ResponseTimeout` (`lab3_C.log` l. 107) aunque S
sí respondió (`lab3_S.log` l. 99): fue la consulta de dirección del primer contacto, igual que
el primer ping del Lab 2.

**Presupuesto de bytes de cada mensaje** (CoAP según el log de S; UDP 8 B; IPv6 comprimido con
IPHC, contexto mesh-local y ambas ML-EID en línea ≈ 19 B; MAC con direcciones cortas 9 B +
seguridad auxiliar 6 B + MIC 4 B + FCS 2 B = 21 B):

| Mensaje | CoAP | + UDP + IPv6 | Trama 802.15.4 | ¿Cabe en 127 B? |
|---|---|---|---|---|
| GET `/env/temp` | 15 B | 42 B | ≈ 63 B | ✓ |
| Respuesta 2.05 | 17 B | 44 B | ≈ 65 B | ✓ |
| Notificación Observe | 19 B | 46 B | ≈ 67 B | ✓ |
| PUT `/act/valve` (CON) | 18 B | 45 B | ≈ 66 B | ✓ |
| Respuesta 2.04 | 13 B | 40 B | ≈ 61 B | ✓ |

6LoWPAN puede comprimir además el encabezado UDP (NHC) a 4 B o menos, así que estos totales
son conservadores. **Cada mensaje es un único paquete de radio**, sin fragmentación.

**Tarea C: Observe durante 5 min** (registro a las 00:18:45, `lab3_S.log` l. 116):

| Ventana | Notificaciones por umbral | Heartbeats | GET que enviaría un sondeo a 1 Hz | Relación |
|---|---|---|---|---|
| 5 min (00:18:45 → 00:23:45) | **30** | **0** | 300 | **1 : 10** |
| Registro completo (5 min 28 s, hasta la cancelación) | 33 | 0 | 328 | 1 : 10 |

Las notificaciones salieron cada 4–24 s, siguiendo la oscilación de ±1 °C en 60 s. Nunca
pasaron los 45 s del heartbeat, por eso hubo 0. Con el tablero (Tarea F) el contador siguió
hasta 67 notificaciones umbral; el tablero reportó **30 notificaciones recibidas y 263
sondeos a 1 Hz evitados** (`lab3/dashboard.png`).

**Tarea D: órdenes a la válvula** (`lab3_S.log` l. 151–156; `lab3_C.log` l. 248–275):

| Prueba | Lo que registró S / imprimió C |
|---|---|
| PUT CON `1` | `OPEN -> 2.04`, respuesta `a1617601`, LED blanco |
| GET | `OPEN -> 2.05`, `a1617601` |
| El mismo PUT `1` dos veces | `OPEN, no change -> 2.04` en ambas: **idempotente** |
| PUT CON `0` | `CLOSED -> 2.04`, `a1617600` |
| PUT `7` (carga inválida) | `payload not {"v": 0\|1} or "0"/"1" -> 4.00`; C recibe una respuesta sin carga; la válvula no se mueve |
| PUT CON con S fuera de la red (`ot thread stop`) | `ResponseTimeout` después de **81,9 s** (`ot uptime` 00:13:41.911 → 00:15:03.768). Predicción RFC 7252: 2–3 s × 31 = **62–93 s** ✓. Incluye ≈ 1–2 s de escritura manual de los comandos |
| PUT NON con S fuera de la red | C imprime solo `Done` y **nada más** en 2 min: sin confirmación ni error |

### 6.10 Lab 3 — Válvula dormida: latencia y energía

**Tarea E: pings a S como SED** (`ot mode -`, `lab3_C.log` l. 288, 301, 314):

| Poll | RTT mín / prom / máx (ms) | Radio encendida para el poll (≈ 10 ms / *T*) |
|---|---|---|
| 1 s | 14 / 464 / 913 | ≈ 1 % |
| 5 s | 362 / 2 181 / 4 410 | ≈ 0,2 % |
| 15 s | 397 / 6 411 / 14 089 | ≈ 0,07 % |

El RTT promedio es ≈ *T*/2 y el máximo ≈ *T*: el ping espera en C hasta el siguiente poll de S.

**Cinco PUT con poll de 5 s, uno cada ≈ 15 s** (`lab3_S.log` l. 189–196):

| PUT | Valor | Recepciones en S | Separación |
|---|---|---|---|
| 1 | abrir | 1 (00:39:07.046) | — |
| 2 | cerrar | **2** (00:39:22.050 y 22.167) | 117 ms |
| 3 | abrir | 1 (00:39:32.163) | — |
| 4 | cerrar | **2** (00:39:47.167 y 47.284) | 117 ms |
| 5 | abrir | **2** (00:39:57.281 y 57.398) | 117 ms |

Las 5 órdenes completas tomaron 94 s en C (`ot uptime` 00:22:26.318 → 00:24:00.603, incluyendo
la escritura y los ≈ 15 s de pausa entre órdenes). No se tomó el tiempo de cada PUT por
separado. Las llegadas en S coinciden con instantes de poll (cada ≈ 5 s exactos), así que
**cada PUT esperó a lo sumo un periodo de poll (≤ 5 s)**.

**Estimación de energía de una válvula dormida**, con datos del *ESP32-C6 Series Datasheet*
v1.5: RX 802.15.4 = **74 mA** (Tabla 5-9), light-sleep = **180 µA** y deep-sleep = **7 µA**
(Tabla 5-11). Supuestos: ≈ 10 ms de radio por poll a corriente de RX y 2× AA ≈ 2 500 mAh.

*I*<sub>media</sub> = 74 mA × 10 ms / *T* + *I*<sub>sleep</sub> · Vida = 2 500 mAh / *I*<sub>media</sub>

| Poll *T* | Poll (mA) | + light-sleep → *I*<sub>media</sub> | Vida 2× AA | Con deep-sleep (cota optimista) |
|---|---|---|---|---|
| 1 s | 0,740 | 0,920 mA | ≈ 113 días (3,7 meses) | ≈ 4,6 meses |
| **5 s** | 0,148 | **0,328 mA** | **≈ 318 días (10,4 meses)** | ≈ 22 meses |
| 15 s | 0,049 | 0,229 mA | ≈ 454 días (14,9 meses) | ≈ 61 meses |

Usamos light-sleep como caso realista porque el SED debe conservar la RAM (estado Thread,
temporizadores) entre polls. Deep-sleep solo es una cota optimista. La estimación no incluye
la transmisión del data request (≈ 1 ms a 119 mA a 0 dBm, Tabla 5-9, unos +0,02 mA a 5 s),
el sensor, el actuador de la válvula, la CPU despierta ni la autodescarga, así que la vida
real será menor. Aun así, a 5 s queda un margen de ≈ 3× sobre la meta de 3 meses. En el
firmware de laboratorio la placa **no** entra en sleep (consola USB activa), así que estos
números son de diseño, no medidos.

### 6.11 Lab 3 — Tablero de Daniela (Tarea F)

`tools/dashboard_coap.py --serial /dev/ttyACM0 --node <S>` (`lab3_C.log` l. 350–354): la misma
página del Lab 0, pero alimentada por **notificaciones Observe** (sin sondeo ni broker) y
manejando la válvula con **PUT CON**. Los pantallazos (`lab3/dashboard.png`,
`lab3/dashboard_grafica_inicio.png`) muestran la gráfica, **30 notificaciones recibidas,
263 sondeos evitados, CBOR de 6 B** y la válvula en estado `open`.

Lo que registró S por los botones del tablero (`lab3_S.log`):

| Hora | Acción en el tablero | Línea en S | Línea |
|---|---|---|---|
| 00:43:43 | Al abrir la página: registro Observe y lectura del estado | `GET /env/temp (observe) … 2.05` · `GET /act/valve: OPEN -> 2.05` | 207–208 |
| 00:44:23 – 00:44:31 | Open ×3 (ya estaba abierta) | `PUT /act/valve (CON): OPEN, no change -> 2.04` | 212–215 |
| 00:44:49 | Close | `PUT /act/valve (CON): CLOSED -> 2.04` | 217 |
| 00:48:07 | Open (pantallazo) | `PUT /act/valve (CON): OPEN -> 2.04` | 237 |

**¿Qué cambió por debajo con respecto al Lab 0?** La página es la misma. Antes, el navegador
hablaba con un servidor HTTP o un broker MQTT a través de Wi-Fi y TCP, y el nodo gastaba
batería sosteniendo esa conexión. Ahora el gateway (C) habla **CoAP sobre UDP por la malla
Thread**: las lecturas llegan **empujadas** por Observe (19 B por aviso, solo cuando cambian)
y cada orden de válvula es un PUT confirmable con respuesta `2.04` y su estado real.

### 6.12 Lab 3 — Problemas encontrados

| Problema | Causa | Solución |
|---|---|---|
| `could not find build configuration` al abrir el monitor | Se compiló en `build_usb/` y el monitor busca `build/` | Abrir el monitor desde dentro de `build_usb/` |
| El primer GET a S dio `ResponseTimeout` aunque S respondió | Consulta de dirección (address query) del primer contacto con una ML-EID | Repetir; desde el segundo GET todo respondió |
| Abrir el monitor de C reinicia la placa y apaga la red en C | `CONFIG_OPENTHREAD_MANUAL_START=y` | Después de cada monitor: `ot ifconfig up`, `ot thread start`, `ot coap start` |
| El script y el tablero no pueden convivir con el monitor de C | Usan el mismo puerto serial | Cerrar el monitor (`Ctrl+]`) antes de lanzarlos y reabrirlo después |
| Hubo que desconectar las placas a mitad del lab | Incidente externo | El firmware quedó grabado; se reabrieron las terminales y se repitió `ot factoryreset` y la formación de la red |

### 6.13 Lab 4 — Sensor real: calidad, fallas y confiabilidad

**Tarea B: calidad de la lectura** (`lab4_S.log`; cálculos en `lab4/scripts/sensor_analysis.py`,
resultados en `lab4/sensor_results.json`):

| Medición | Resultado | Detalle |
|---|---|---|
| Resolución | **0,0625 °C** | Las lecturas se mueven en pasos de 1/16 °C (25,62 → 25,69 → 25,75; el log redondea a 2 decimales) |
| Ruido (30 lecturas, 00:06:04–00:07:04) | σ entre muestras seguidas = **0,034 °C**; σ total = 0,13 °C; rango = 0,44 °C | El rango lo domina una **deriva monótona** (25,75 → 25,31 °C) mientras la sonda se enfriaba después de manipularla, no ruido aleatorio. El ruido real es de ±1 paso |
| Offset | **No medido** | No tuvimos un termómetro de referencia. **Lo que sí sabemos:** la sonda es consistente (ruido de ±1 paso, respuesta coherente al soplido, 0 fallos) y sus lecturas (23–27 °C) son plausibles para un cuarto en Bogotá de noche. **Lo que no sabemos:** si tiene un sesgo fijo, que es justo lo que pregunta Daniela con sus "dos grados de más". Una sonda consistente puede estar descalibrada. **Forma barata de medirlo sin termómetro:** un baño de hielo con agua (vaso lleno de hielo picado, agua y agitación) está a **0,0 °C**; como la sonda es impermeable, la lectura en el baño es directamente el offset en 0 °C. Queda como trabajo pendiente |
| Soplido (00:08:20–00:09:52) | Base 24,75 °C → pico **27,81 °C** (+3,06 °C) a los 12 s | Mitad de la subida (26,28 °C) en **≈ 6 s**; mitad de la bajada en ≈ 12 s; vuelta a ±0,1 °C de la base en ≈ 60 s. La lentitud es la **masa térmica** del tubo de acero |
| Notificaciones en el soplido | **6** por umbral (00:08:27–00:08:53) y luego heartbeats CON cada 45 s | `lab4_S.log` l. 186–239 |
| Plausibilidad | 90 → `Rejected … outside -40..85 C`; 31,5 → `Rejected … jumped +6.9 C`; **25,5 → aceptada y notificada** | l. 244–249; `soilsense stats`: **2 rejected** (l. 251–255) |

![Ruido y soplido del DS18B20](lab4/ds18b20_ruido_soplido.png)

**Tarea C: sensor muerto o nodo muerto:**

| Falla | Lo que recibe C | Tiempo hasta que C puede saberlo |
|---|---|---|
| **Sensor desconectado, nodo vivo** | Primero el valor viejo con su edad (Max-Age 47 → 31 → 10 s, l. 261–264); después **5.03** con `6e6f2066726573682072656164696e67` = "no fresh reading", a cada GET y como notificación que **termina la observación** (l. 265–269) | **60,1 s** desde la última lectura buena (00:13:36,4 → 00:14:36,5). Repetición con el tablero: 60,9 s (00:27:18,4 → 00:28:19,3, l. 302–306) |
| **Nodo fuera de la red** (`ot thread stop`) | **Nada** en la observación: los heartbeats CON de S fallan (`Notification failed (-1)`, l. 277–279). El GET CON termina en `ResponseTimeout` | **≈ 83,4 s** (`ot uptime` 00:21:24.202 → 00:22:47.602, `lab4_C.log` l. 161–168); sin heartbeat a los 45 s |

**Tablero de Daniela con el sensor desconectado** (`lab4_C.log` l. 172–195; pantallazos
`lab4/dashboard_sensor_perdido.png` y `lab4/dashboard_sensor_recuperado.png`): a los ≈ 60 s el
tablero muestra en naranja **"Waiting: no fresh reading"**. La gráfica **se queda plana en el
último valor** (23,38 °C), así que Daniela tiene que leer el aviso, no solo la línea. Al reconectar
la sonda, el script registró `No notification for a while: registering again` y la vista volvió
sola a **"Connected. Receiving CoAP Observe notifications"** (registro a las 00:29:29, 31 s después
de `Sensor back`).

**Tarea D: confiabilidad y resiliencia:**

| Prueba | Resultado | Evidencia |
|---|---|---|
| Fallos con radio tranquila (2 min) | **64 lecturas, 0 fallidas (0,0 %)**, 0 rechazadas | `lab4_S.log` l. 316–323 |
| Fallos con radio ocupada (2 min, 10 pings/s) | **75 lecturas, 0 fallidas (0,0 %)**; los 1 200 pings, 0 % de pérdida, RTT 15,1 ms | `lab4_S.log` l. 325–332; `lab4_C.log` l. 1449 |
| Autorrecuperación del sensor | `Sensor back after 77 failed reads` en la **primera** lectura después de reconectar (00:16:12,4); `Fresh readings again: GET answers 2.05` 0,2 s después; el siguiente GET respondió 2.05 (00:16:21) | l. 270–272 |
| ¿La observación se reanudó sola? | **No** en el shell (`observers must register again`; hubo que repetir `ot coap observe`). **Sí** en el tablero, que se vuelve a registrar solo | l. 271, 273; `lab4_C.log` l. 189 |
| Reinicio de S (botón RST) | Ver la tabla siguiente | l. 333–396 |

| Después del reinicio de S… | ¿Sobrevive? | Quién tiene que actuar |
|---|---|---|
| Red (dataset Thread en NVS) | **Sí, guardada**, pero `ot state` = **`disabled`** porque el firmware no arranca la radio solo (`MANUAL_START`) | **Una persona** (o un firmware de producción con arranque automático): `ot ifconfig up` + `ot thread start` |
| Lecturas del sensor | **Sí**: vuelve a leer a los 2 s (`last good: 23.38 C, 0 s ago`, l. 378) | Nadie |
| Contadores | **No**: se borran (`3 reads in 4 s`, l. 379) | Nadie; se pierde el historial de fallos |
| Observación de C | **No**: S olvidó a sus observadores; en ≈ 2 min no llegó ninguna notificación (l. 386–389) | **El cliente** debe registrarse de nuevo (lo hicimos a las 00:06:45, l. 389) |
| Alcanzabilidad desde C | Vuelve, pero los **dos primeros GET fallaron** con `ResponseTimeout` mientras C volvía a resolver la dirección (`lab4_C.log` l. 1453–1456) | Nadie (se resuelve solo al tercer intento) |

#### Tarea E — Tabla de la clase (nuestra fila)

| Sensor | Resolución | Ruido (1 min) | Offset | Soplido: subida / mitad | Notificaciones | Tiempo de lectura | Fallos tranquila / ocupada | ¿Se recupera solo? |
|---|---|---|---|---|---|---|---|---|
| **DS18B20** (este equipo) | 0,0625 °C | ±0,034 °C (σ entre muestras) | no medido (sin referencia) | +3,06 °C / ≈ 6 s | 6 (umbral) | ≈ 761 ms | 0 % / 0 % | Sí (sensor); los observadores deben registrarse de nuevo |
| *DHT22 (otro equipo)* | ____ | ____ | ____ | ____ | ____ | ____ | ____ | ____ |
| *DHT11 (otro equipo)* | ____ | ____ | ____ | ____ | ____ | ____ | ____ | ____ |
| *BMP280 (otro equipo)* | ____ | ____ | ____ | ____ | ____ | ____ | ____ | ____ |

> Las filas de los otros sensores (DHT22, DHT11, BMP280) las aportan otros equipos en la tabla
> compartida del curso. Esta sesión se hizo fuera del laboratorio y el equipo no tuvo acceso a esa
> tabla. Las comparaciones entre sensores de la Q4 y de la Tarea F se basan en sus protocolos y
> datasheets, no en mediciones de otros equipos, y las celdas se completarán si el curso publica la
> tabla.

#### Tarea F (opcional) — ¿Qué cuesta una lectura?

**Tiempo de lectura medido:** el DS18B20 tarda **≈ 761 ms** por lectura (mín. 760,2 ms, máx.
779,7 ms en todas las corridas). Casi todo es la conversión de 12 bits que hace **la propia
sonda** (750 ms máximo según su datasheet); la CPU solo interviene en las ranuras 1-Wire de unos
pocos µs. Por comparación con los otros sensores (tabla de la clase): un DHT entrega su trama en
≈ 5 ms, pero cronometrada bit a bit por la CPU, y un BMP280 en modo forzado tarda unos ms
por I²C.

**Energía por hora: leer cada 2 s contra una notificación Observe.**

| Concepto | Cálculo | Carga por hora |
|---|---|---|
| Lectura cada 2 s (sonda en conversión, ≈ 1,5 mA máx. según el datasheet del DS18B20) | 1 800 lecturas/h × 0,75 s × 1,5 mA | **≈ 0,56 mAh** (≈ 0,56 mA de promedio) |
| Una notificación Observe (trama de ≈ 67 B ≈ 2,1 ms de aire a 250 kb/s; TX a +20 dBm = 305 mA, Tabla 5-9; ≈ 3 ms con CSMA + ≈ 2 ms de RX del ACK a 74 mA) | 305 mA × 3 ms + 74 mA × 2 ms ≈ 1,06 mA·s | **≈ 0,0003 mAh** por notificación |
| Notificaciones en una hora tranquila (1 heartbeat cada 45 s = 80/h) | 80 × 0,0003 mAh | **≈ 0,024 mAh** |

**Leer la sonda cada 2 s cuesta unas 20 veces más energía por hora que todas las notificaciones
de una hora tranquila**, y unas 1 900 veces más que una notificación suelta. Para un nodo a
batería (ADR-004: ≈ 0,33 mA de presupuesto total) la lectura cada 2 s se comería casi dos tercios
del presupuesto. Opciones para producción: leer cada 30–60 s (la temperatura del suelo cambia en
minutos, no en segundos) o bajar a 9 bits (≈ 94 ms de conversión, 0,5 °C de resolución). El costo
de la CPU despierta durante la lectura no se incluye: en este firmware la placa no duerme.

### 6.14 Lab 4 — Problemas encontrados

| Problema | Causa | Solución |
|---|---|---|
| Sin protoboard | — | La sonda trae conectores hembra que entran directo en los pines 3V3, GND y 18 de la placa |
| Solo aparecía un puerto `ttyACM` | Una placa se había desconectado al conectar la otra | Conectar S primero (`ttyACM0`) y C después (`ttyACM1`) y verificar con `ls` antes de flashear |
| El primer `ot uptime` de la prueba de nodo caído se escribió tarde | Error de operación | Se repitió la medición (83,4 s) |
| El tablero se detuvo con `Ctrl+Z` en lugar de `Ctrl+C` | El proceso quedó suspendido en segundo plano | Cerrarlo con `kill %1` o `pkill -f dashboard_coap` antes de reutilizar el puerto |
| No hubo termómetro de referencia | Sesión fuera del laboratorio | Offset no medido; propuesta: baño de hielo (0,0 °C) |

---

### 6.15 Lab 5 — Presupuesto de latencia a través del Border Router

| Tramo | Promedio | Mediana | Serie |
|---|---|---|---|
| Portátil → OTBR (Wi-Fi, ahorro desactivado) | 9,0 ms | 8,2 ms | 6,10 / 6,15 / 7,32 / 7,63 / 8,10 / 8,38 / 8,68 / 9,99 / 11,8 / 15,9 ms |
| Portátil → OTBR (Wi-Fi, ahorro activado) | 291,8 ms | — | 54,2 … 1 051,9 ms; 5 duplicados |
| Portátil → S (`ping -6`) | 115,6 ms | 38,0 ms | 33,3 / 33,8 / 32,9 / 34,0 / 37,6 / 38,5 / 74,8 / 171 / 262 / 439 ms |
| Portátil → S (CoAP GET) | — | **33 ms** (32–36) · 46 ms (32–444) | 2 series de 10, 10/10 `2.05` |
| C → S dentro de la malla (`ot ping`) | 13,3 ms | — | 12 / … / 19 ms |

**Latencia que agrega el OTBR = (portátil → S) − (portátil → OTBR):**
- **Con medianas:** 38,0 − 8,2 = **29,8 ms** (por CoAP: 33 − 8,2 = 24,8 ms). **Cumple** la meta de < 100 ms.
- **Con promedios**, como pide el enunciado: 115,6 − 9,0 = **106,6 ms**. **No la cumple**, pero
  ese promedio lo dominan 3 de 10 muestras (171–439 ms), con ráfagas del mismo tipo que las del
  Wi-Fi con ahorro activado. Las otras 7 están entre 33 y 39 ms.

**Conclusión:** el costo propio del borde es de ≈ 25–30 ms (reenvío en la S3, el UART Spinel a
460 800 bps y un salto 802.15.4 de ≈ 13 ms). **La variabilidad la pone el Wi-Fi, no el OTBR.**
Para una línea base sin ambigüedad habría que repetir las dos series en el mismo minuto, con
el ahorro apagado y 30 muestras.

### 6.16 Lab 6 — Costo de DTLS

| | Sin cifrar (Lab 5) | CoAPS (Lab 6) |
|---|---|---|
| GET `/env/temp`, solicitud / respuesta (CoAP) | 15 / 17–19 B | 17 / 19 B + **29 B** de DTLS = 46 / 48 B |
| GET desde el portátil, mediana | 33–46 ms | **36 ms** (sesión abierta) |
| Primer contacto | 0 (sin sesión) | Handshake de 164–165 ms (portátil), 100 ms (malla) |
| Energía del nodo por lectura (RX a 74 mA) | 1,6 mC | 1,6 mC con la sesión abierta; 9,0 mC con un handshake por lectura |

Vuelos del handshake medidos en el cable (bytes de UDP): **67** (ClientHello) → **60**
(HelloVerifyRequest con cookie de 32 B) → **99** (ClientHello + cookie: 67 + 32) → **120**
(ServerHello + ServerHelloDone) → **109** (ClientKeyExchange con la identidad +
ChangeCipherSpec + Finished cifrado) → **67** (ChangeCipherSpec + Finished). Total: **522 B** en
3 idas y vueltas.

### 6.17 Lab 7 — Telemetría y detección

| Métrica | Valor | Nota |
|---|---|---|
| Notificación de `/sys/health` | 45 B de CoAP (30 B de CBOR) + 29 B de DTLS | `lab7_S.log` |
| Periodo | 60 s | ADR-007 |
| Radio activa por día | ≈ 13 s (≈ 9 ms × 1 440) | Calculado (ADR-007) |
| Carga por año, peor caso | ≈ 260 mAh (≈ 10 % de 2 AA) | Calculado |
| Clave incorrecta → contador visible | **71 s** (acción 17:58:49 → reporte 18:00:00) | `lab7_drills.log`; el nodo registró los 4 fallos entre 17:59:06 y 17:59:13 |
| Nodo callado → rojo | No cronometrado; ≤ 160 s por diseño | Umbral de 150 s + refresco de 10 s |
| Batería baja → rojo | No cronometrado; ≤ 70 s por diseño | Periodo de 60 s + 10 s |
| Reinicio → visible | No cronometrado en el Lab 7; 97–135 s en el Lab 8 | El temporizador de silencio de 150 s del puente |

### 6.18 Lab 8 — Simulacros con hora

| Hora (15-dic) | Evento | Fuente |
|---|---|---|
| 18:25:39 | S (north) arranca con v1.0.0 (`up` = 1511 a las 18:50:50) | `lab8_drills.log` |
| 18:33:40 | `test_e2e.py`: 10/10 | `lab8_e2e.log` |
| 18:47:17–18:48:03 | `ot macfilter addr denylist` en S (entre dos líneas con hora) | Consola de S |
| 18:47:06 | Último reporte de north antes del aislamiento | `lab8_drills.log` |
| 18:50:03 | S: `Thread role: leader` (00:24:24.236) | Consola de S |
| 18:50:34 | S: **`FAILSAFE … closing it`** (00:24:54.861) | Consola de S |
| 18:50:50 | north vuelve al tablero (RSSI −65 dBm al reengancharse) | `lab8_drills.log`; `lab8/20_…jpg` |
| 18:51–19:03 | Inundación con el puente activo: reportes cada 60 s, `up` siempre creciente | `lab8_drills.log`; `lab8/18`, `19` |
| 19:02:52 / ≈ 19:03:07 | Último reporte de north / RST de north | `lab8_drills.log` |
| 19:05:22 | north de vuelta (`up` = 135) → **≈ 135 s** | `lab8_drills.log` |
| ≈ 19:04:20 | south arranca tras `health stall` → `rst:0xc (SW_CPU)` | Consola de C |
| 19:05:57 | south de vuelta (`up` = 97) → **≈ 97 s** | `lab8_drills.log` |
| ≈ 19:09–19:17:3x | El puente no consigue sesión con ningún nodo (26 intentos fallidos cada uno) | `lab8_e2e.log` l. 288–341 |
| 19:13:55–19:17:10 | Apagón del OTBR (desenchufado) | Bitácora de Juan |
| 19:17:41 / 19:17:50 | north / south de vuelta → **31 s / 40 s** | `lab8_drills.log` |

### 6.19 Labs 5–8 — Problemas encontrados (lecciones de operación)

1. **`ot coap start` en el servidor** ocupa el puerto 5683 → `4.04` a todo (Lab 5).
2. **Overlay de sensor equivocado** en un build hecho en otro PC → 100 % de lecturas fallidas
   (Lab 5). Lección: verificar `sensor:` en `soilsense stats` después de cada flash.
3. **El flash falla si otro proceso tiene abierto el puerto** (`Lost connection`,
   `Write timeout`, `No more data to read`). Se arregla con `fuser -k /dev/ttyACM0` antes de
   flashear.
4. **Terminal sin el entorno de Python** (`No module named 'aiocoap'`, `flask`): cada terminal
   nueva, y cada `script`, necesita `source ~/zephyrproject/env.sh`.
5. **La ruta RA no siempre llega**; se agrega a mano (Lab 7).
6. **Un nodo puede quedar en una partición propia** (`leader`) después de una
   interrupción. En el Lab 5 dejó a S inalcanzable desde fuera; en el Lab 8, las particiones
   se fusionaron solas en < 2 s.
7. **Varios puentes a la vez** agotan los 4 observadores de un nodo (Lab 7). Debe correr uno
   solo, detenido con `Ctrl+C`.
8. **El monitor del USB nativo reinicia la placa al reconectarse** y tapa el motivo del
   reinicio del watchdog (`rst:0x15` en lugar de `0xc`, Lab 8).
9. **Dos versiones de Zephyr** en el equipo (Lab 8, ADR-008).

---

## 7. Lista de ética y sostenibilidad

*   [x] **Lab 1:** Verificamos que la interferencia no afecte a los vecinos.
    - El **barrido de energía es pasivo**: `ot scan energy` solo escucha y no transmite.
    - El **canal 25 está fuera de todas las redes Wi-Fi observadas** (ADR-001), así que nuestro
      tráfico no cae dentro de los 20 MHz de ninguna de ellas.
    - **Ráfagas cortas y ciclo de trabajo bajo:** 100 pings de 64 B por punto (≈ 1 s por
      punto en el aire) y CSMA-CA, que cede el canal cuando está ocupado.
    - **TX 20 dBm solo durante la medición de alcance.** La potencia queda en 0 dBm en el
      banco, y la recomendación de producción usa 20 dBm solo porque el margen lo exige.
    - **Radios apagadas cuando no se mide:** `ot thread stop` / `ot ifconfig down` o placas
      desconectadas; y con `MANUAL_START` la radio no transmite sola al encender.
    - BLE y Wi-Fi del ESP32-C6 quedan deshabilitados (latentes), así que no hay emisiones extra.
*   [x] **Lab 2:** Solo nuestra propia red y radios apagadas después de la prueba.
    - **Red propia con dataset aleatorio:** `ot dataset init new` generó una network key, un
      PAN ID (`0x6f2a`) y un nombre de red (`OpenThread-6f2a`) aleatorios. Las placas B y C se
      unieron solo con el dataset exportado de A. No nos unimos a redes de otros grupos, y
      `ot factoryreset` borró el dataset del Lab 1 antes de empezar.
    - **Canal 25 (ADR-001)**, fuera de las redes Wi-Fi vecinas, y **TX 0 dBm** en el
      escritorio: la potencia mínima necesaria para placas a centímetros.
    - **Radios apagadas al terminar:** `ot macfilter rss clear`, `ot thread stop` y
      `ot ifconfig down` en A y C (`lab2_A.log` l. 1928–1932: `Thread role: disabled`;
      `lab2_C.log` l. 267–272). B quedó desconectada físicamente.
*   [x] **Lab 3 — Safety: la válvula recibe OPEN y la red muere antes del CLOSE.**
    - **Lo vimos en el propio laboratorio:** la última orden del tablero fue `OPEN -> 2.04`
      (`lab3_S.log` l. 237) y después apagamos la radio de S (`ot thread stop`, l. 246–248).
      Con el firmware actual, la válvula **se quedaría abierta indefinidamente**. En el campo
      eso significa inundar el cultivo y gastar agua y la batería del actuador.
    - **Diseño seguro propuesto (para implementar en el firmware del nodo):**
      1. **Toda apertura tiene un tiempo máximo.** La válvula se **cierra sola** después de
         **30 min** abierta si no recibe un nuevo `PUT {"v": 1}` que renueve la orden (un
         *lease*). El gateway renueva cada ≈ 10 min mientras el riego deba continuar. 30 min
         cubre un turno de riego típico (el valor final lo fija el agrónomo de Daniela) y
         limita el daño a un turno perdido.
      2. **Pérdida de la red:** si el nodo pierde a su padre Thread (rol `detached`) por más de
         **2 min**, que es más que los ≈ 82 s del timeout CON y los 9 s de recuperación de la
         malla del Lab 2 (así un fallo transitorio no la cierra), **cierra la válvula de
         inmediato**. Ante la duda, el estado seguro es *cerrada*: un riego que no ocurre se
         recupera con la siguiente orden, una inundación no.
      3. **Al reiniciar** (corte de energía, watchdog), la válvula arranca **cerrada** y
         reporta `{"v": 0}`; nunca restaura un OPEN guardado.
      4. **El gateway nunca da por hecha una orden sin `2.04`.** Un `ResponseTimeout` genera
         una alerta para Edwin (§2), y el tablero muestra el estado *confirmado*, no el
         *pedido*.
    - **Periodo de poll justificado por una necesidad de los stakeholders:** 5 s (ADR-004),
      porque Edwin necesita que una orden llegue en menos de 5 s (medido: máx. 4,4 s) y
      Daniela necesita que las pilas duren más de 3 meses (estimado: ≈ 10 meses).
    - **Radios apagadas al terminar:** S con `ot thread stop` + `ot ifconfig down`
      (`lab3_S.log` l. 246–248, `disabled`). C reiniciada al abrir el monitor, con
      `ot state` = `disabled` (`lab3_C.log` l. 439–440). Red propia con dataset aleatorio
      (`OpenThread-816c`) en el canal 25 de ADR-001.
*   [x] **Lab 4 — Safety: una regla de riego usa `/env/temp`. ¿Qué hace ante un 5.03 o ante
    ninguna respuesta?**
    - **Principio:** ante la duda, la válvula **no abre**. Un riego que se pospone se recupera
      con la siguiente decisión; un riego disparado con un dato falso o viejo desperdicia agua y
      puede dañar el cultivo, y una válvula abierta sin supervisión es la falla grave del Lab 3.
    - **Ante un 5.03 ("no fresh reading", sensor muerto, nodo vivo):** la regla **no usa ningún
      valor guardado**. Pasa al **modo por defecto**: no inicia riegos nuevos que dependan de la
      temperatura, deja que los riegos en curso terminen por su tiempo máximo (lease de 30 min,
      §7 del Lab 3) y **alerta a Edwin: "sensor de la parcela X sin lectura"**. Reintenta según el
      Max-Age 10 del 5.03. Si el 5.03 dura más de **10 min**, pasa al **horario fijo de respaldo**
      que defina el agrónomo (p. ej., riego corto a la hora habitual), marcado en el tablero como
      "riego sin sensor".
    - **Ante ninguna respuesta (nodo caído):** se espera hasta el **`ResponseTimeout` de ≈ 83 s**
      o hasta que falten **2 heartbeats** (90 s). Después: los comandos a válvulas de ese nodo se
      consideran **no entregados**, la válvula se cierra sola al perder la red durante más de
      2 min (diseño del Lab 3) y la alerta a Edwin es "nodo X sin comunicación" (distinta de la
      del sensor, para que la cuadrilla lleve lo correcto: una sonda o una batería o un nodo).
    - **Plazos por defecto:** 60 s para declarar un dato vencido (contrato), ≈ 83–90 s para declarar
      un nodo caído, 10 min de 5.03 continuo para pasar al horario de respaldo.
    - **El contrato declara la exactitud real del sensor:** DS18B20 **±0,5 °C** (−10..85 °C), con
      el offset contra referencia **sin medir**. Una regla que compare con un umbral (p. ej., "regar si
      > 30 °C") debe usar un margen de al menos ±0,5 °C para no oscilar por la incertidumbre.
    - **Radios apagadas al terminar:** `ot thread stop` + `ot ifconfig down` en S (`lab4_S.log`
      l. 391–395) y en C (`lab4_C.log` l. 1466–1469). Red propia `OpenThread-6c54` en el canal 25.
*   [x] **Lab 5 — Sostenibilidad: el sistema funciona localmente, sin la nube y sin el
    Border Router.**
    - **Evidencia:** con la S3 desenchufada, C le mandó a S `PUT /act/valve 1` por su
      dirección mesh-local y S respondió `2.04`, `OPEN -> 2.04, request 18 B`
      (`lab5_S.log` l. 122). En el apagón del Lab 8 se repitió: GET en 22 ms y PUT en
      23 ms sin OTBR.
    - Ningún nodo depende de un servicio en Internet para medir ni para actuar. El OTBR es
      la ventana hacia fuera, no la columna del riego (ADR-005). Si la nube o el proveedor
      desaparecen, la finca sigue con su malla, sus contratos CoAP abiertos y su propio broker.
    - **Seguridad, brecha declarada:** **quien tenga el cable USB del OTBR lo controla**.
      La consola de la S3 (y la de cada nodo) no pide autenticación: puede borrar el dataset,
      cambiar el Wi-Fi o leer la network key (`ot dataset active -x`). En producción la
      consola debe deshabilitarse en el build o protegerse, y el equipo ir en una caja
      cerrada.
    - **Privacidad, brecha declarada:** **cualquier persona conectada al hotspot podía leer
      a S y abrir la válvula**. El CoAP del Lab 5 viaja sin cifrar y sin autenticación por el
      Wi-Fi: lo demostramos sin querer cuando un `PUT` del tablero llegó a S desde la
      dirección del portátil. Se cierra en el Lab 6.
*   [x] **Lab 6 — Privacidad: cifrado habilitado; seguridad: la orden falsificada,
    rechazada.**
    - **Qué queda cifrado en tránsito:** la temperatura, el estado y las órdenes de la
      válvula, y desde el Lab 7 también la salud (todo `/env/temp`, `/act/valve` y
      `/sys/health`). Va de punta a punta entre el cliente y el nodo (DTLS, AES-128-CCM-8),
      a través del OTBR y del Wi-Fi. La captura tiene **0 bytes legibles** (`a1 61 74`
      ausente).
    - **Lo que sigue a la vista** en el Wi-Fi: que existe un nodo, su dirección IPv6, el
      puerto 5684, el tamaño y la hora de cada mensaje. Un observador puede inferir la
      actividad (por ejemplo, cuándo se riega) por el patrón de tráfico, aunque no el
      contenido.
    - **Seguridad (mostrada, no declarada):** con una clave incorrecta, S no respondió y
      no registró ninguna petición. Con el CoAP sin cifrar (5683), sin respuesta. El
      `PUT /act/valve 1` falsificado no tiene cómo llegar al recurso.
    - **Transparencia:** **en el lab la clave está fija en el build**: el Kconfig de
      `lab6_secure` trae un valor por defecto (`soilsense-lab-6`) y nuestro build la pasó
      por la línea de comandos (`-DCONFIG_LAB_PSK=…`), así que queda en el historial de la
      terminal y dentro del binario. En el Lab 8 pasó a `secrets.conf`, fuera de git. **En
      producción:** una clave por dispositivo, inyectada en fábrica en almacenamiento seguro
      (cifrado de flash, proveedor PSA seguro), y nunca en el repositorio ni en la línea de
      compilación (ADR-006, ADR-008).
*   [x] **Lab 7 — Minimización de datos y transparencia sobre el destino de los datos.**
    - **Lo que decidimos no reportar:**
      - ni ubicación GPS ni coordenadas del nodo (la finca ya sabe dónde lo instaló);
      - ni identidad de personas: el puente no registra quién mira el tablero;
      - ni la lista de vecinos con sus direcciones MAC;
      - ni el historial de lecturas guardado en el nodo;
      - ni datos de depuración (heap, pila, logs).

      `/sys/health` tiene **4 campos** (batería, RSSI, uptime, handshakes fallidos), y la
      temperatura sigue siendo un solo valor. Lo que no ayuda a decidir algo, no sale.
    - **A dónde van los datos:**
      - **A qué broker:** un Mosquitto en Docker en el **portátil de Mateo**
        (`10.227.100.115:1883`), dentro del hotspot de la finca.
      - **Quién puede suscribirse:** el broker del lab es **anónimo y sin TLS**
        (`allow_anonymous true`), así que **cualquiera en el mismo Wi-Fi** puede suscribirse a
        `soilsense/#`. Grafana permite ver sin iniciar sesión (rol Viewer anónimo). El cifrado
        DTLS termina en el puente: **del puente en adelante los datos viajan en claro** dentro
        del portátil y de la red local.
      - **Cuánto tiempo se guardan:** InfluxDB los guarda **sin límite** con la configuración
        por defecto.
    - **Para el piloto:**
      - broker con usuario y contraseña (o certificados) y TLS en el 8883;
      - Grafana con inicio de sesión;
      - **retención de 90 días** para la telemetría;
      - un aviso a Daniela de qué se guarda y dónde.
*   [x] **Lab 8 — Evaluación ética final.**

    **Inventario de datos de SoilSense v1.0.0:**

    | Dato | Lo recoge | Viaja por | Se guarda en | Quién lo ve | Cómo lo borra Daniela |
    |---|---|---|---|---|---|
    | Temperatura del suelo (`/env/temp`) | Nodo (DS18B20) | CoAPS → puente → MQTT | InfluxDB, bucket `soilsense` (portátil de la finca) | Daniela y GreenField (Grafana) | Borrar el bucket o una ventana de tiempo (`influx delete --bucket soilsense --start … --stop …`), o `docker compose down -v` para borrar todo el volumen |
    | Estado de la válvula y órdenes | Nodo | CoAPS | Log del nodo (RAM, se pierde al reiniciar); no se guarda en InfluxDB | Quien tenga la PSK | Se pierde al reiniciar el nodo |
    | Salud (batería, RSSI, uptime, `hsfail`, versión) | Nodo | CoAPS → MQTT | InfluxDB | Edwin y Gustavo (operación) | Igual que la temperatura |
    | Direcciones IPv6 de los nodos y del cliente | Red | — | Logs de las consolas y del puente | Equipo técnico | Borrar los logs |
    | Credenciales (PSK, clave Wi-Fi, network key) | Instalador | — | `secrets.conf` y flash de cada placa; NVS del OTBR | Instalador | `ot factoryreset` en cada placa; borrar `secrets.conf` |

    **Las cuatro preguntas:**
    1. **Si GreenField cierra en cinco años, ¿la finca de Daniela sigue regando?** **Sí, si
       la regla de riego corre en la finca.**
       - La malla, los nodos, el OTBR y el broker no dependen de ningún servidor de GreenField
         (Lab 5, Tarea F; apagón del Lab 8).
       - Los protocolos son abiertos y documentados (Thread, CoAP, CBOR, DTLS, MQTT), así que
         otro proveedor o un técnico local puede seguir operándola.
       - **Riesgos:**
         - hoy la regla de riego no está implementada; si GreenField la pusiera en su nube,
           esa dependencia sí haría que la finca dejara de regar;
         - sin la PSK y sin un mecanismo de actualización (pilar 2, no implementado), nadie
           podría corregir un error del firmware.

       **Compromiso:** entregar a Daniela las claves y el código fuente (*escrow*) en caso de
       cierre.
    2. **¿Qué podríamos dejar de recoger?**
       - El **RSSI** cada minuto (bastaría cuando cambia mucho, o una vez por hora).
       - La **batería simulada** (en producción, la real).
       - El **historial ilimitado** en InfluxDB (bastan 90 días de telemetría y lo que
         Daniela quiera conservar de la temperatura).

       La temperatura no se puede eliminar, porque es el producto.
    3. **¿Quién se beneficia y quién podría quedar en desventaja?**
       - **Se benefician:** Daniela (menos agua y menos viajes al campo), GreenField (servicio
         recurrente), el ambiente (agua) y la cuadrilla de Edwin, porque el tablero distingue
         sensor muerto, nodo muerto y ataque y le ahorra viajes en vano.
       - **Podrían quedar en desventaja:**
         - **trabajadores de campo** cuyo trabajo de revisar y regar se automatiza, o cuya
           actividad se vuelve observable por el patrón de órdenes;
         - **fincas pequeñas sin buen Wi-Fi ni personal técnico**, para quienes un sistema
           que necesita un portátil con Docker y un hotspot es una barrera;
         - **vecinos que comparten el agua**: si una finca riega más eficientemente pero
           extrae lo mismo, el beneficio no llega a la cuenca.
    4. **¿Qué cambiaríamos si la ética fuera un requisito desde el primer día?**
       - Válvula **a prueba de fallos y cerrada al arrancar** desde el Lab 3, no desde el Lab 8.
       - **Cifrado y autenticación desde el primer CoAP** (el Lab 5 expuso la válvula al
         hotspot).
       - **Clave por dispositivo** y consola deshabilitada en producción.
       - **Broker con autenticación y retención limitada** desde el diseño.
       - **Un inventario de datos** escrito antes de agregar cada campo.
       - **Plan de fin de vida:** cómo se recupera la flota, cómo se borran las credenciales
         (`ot factoryreset`) y cómo se reciclan las placas y las pilas.

    **Válvula mostrada fallando cerrada:** `FAILSAFE: no neighbour for 30 s with the valve
    open: closing it` (Lab 8, 00:24:54.861).

---

## 8. Análisis de puntos de vista

| Punto de vista | Labs | Aspectos documentados |
|---|---|---|
| **Foundational** | 1, 2, 5 | Propagación RF (Friis, n ≈ 2, dos rayos y Fresnel), ruido y coexistencia con Wi-Fi, umbral de RSSI contra PER; mapeo PED/SCD. Direcciones IPv6 en Thread y compresión 6LoWPAN (Lab 2). **Patrón de sistema empresarial (Tabla A.3, Figura A.5):** el OTBR como IoT gateway alojado en el SCD, con la evaluación de sus seis funciones. **Patrón de redes empresariales (Tabla A.4, Figura A.6):** las redes de proximidad, acceso, servicios y usuario con nuestras direcciones (Lab 5) |
| **Patrón de sistema empresarial** (Tabla A.3 / Figura A.5) | 5, 6, 7 | El OTBR como **IoT gateway alojado en el SCD** con la evaluación de sus seis funciones (Lab 5); el RAID completo después: gestión de acceso (Lab 6) e intercambio (Lab 7), que hace la fusión de información pendiente (§4) |
| **Patrón de redes empresariales** (Tabla A.4 / Figura A.6) | 5 | Las redes de proximidad (Thread), acceso (Wi-Fi del hotspot), servicios (tablero y NAT64 → 8.8.8.8) y usuario (celular de Daniela), con nuestras direcciones (§4) |
| **Business** | 1, 3, 8 | Costo por espaciamiento (Lab 1), batería de ≈ 10 meses por válvula dormida (Lab 3) y el **caso de negocio con evidencia** (Lab 8, Tarea E), abajo |
| **Usage** | 1, 2, 3, **7** | Tarjetas de campo de Edwin (Labs 1–4). **Lab 7:** quién mira qué (Grafana: Edwin y Gustavo; tablero: Daniela), el ciclo de vida de una alarma (verde → rojo → diagnóstico por patrón → cuadrilla → verde), las reglas "un nodo en rojo = el nodo; todos en rojo = infraestructura" y los simulacros de silencio, batería, clave y reinicio |
| **Functional** | 2, 3, 6, 7 | Roles Thread (Lab 2). Contratos CoAP con CDDL, Observe y CON (Lab 3). **RAID** completo: gestión de acceso (CoAPS, Lab 6) e intercambio (puente CoAP → MQTT, Lab 7); el **OMD** con `/sys/health` (Lab 7) |
| **Trustworthiness** | **4, 6** (y 7–8) | Primera auditoría con el sensor real (Lab 4); confidencialidad, integridad y autenticación con DTLS y el STRIDE del Lab 6; detección (Lab 7); disponibilidad y seguridad (*safety*) con los simulacros del Lab 8. Ver §9 |
| **Construction** | 8 | El patrón de sistema IoT (Tabla 12) del binario v1.0.0, en §10 |

### Caso de negocio con evidencia (Lab 8, Tarea E; ISO/IEC 30141 §6.3, Tabla 3)

**1. Capacidades que generan valor.** El valor está en cerrar el ciclo dato → decisión →
acción sin visitas al campo. La sonda entrega una lectura con frescura declarada, y un 5.03 a
los 60 s si muere (Lab 4). La orden a la válvula llega en 23 ms dentro de la malla y en
≈ 33–46 ms desde el celular de Daniela (Labs 5–6). Una válvula dormida dura ≈ 10 meses con dos
AA (ADR-004). GreenField captura el valor en agua y en visitas ahorradas: el tablero distingue
sensor muerto, nodo muerto y ataque (Labs 4 y 7), así que la cuadrilla sale con la pieza
correcta.

**2. Un modelo nuevo: riego como servicio.** Un SLA solo se vende si se mide, y
`/sys/health` mide cada nodo cada 60 s por ≈ 13 s de radio al día (ADR-007). La flota volvió
sola en 31–40 s tras el apagón del Border Router y en ≈ 97 s tras un firmware colgado, y la
suite de punta a punta pasa 10/10 (Lab 8). Los datos quedan en la finca (broker local), así que
Daniela conserva su propiedad y GreenField cobra por disponibilidad. Para firmar el SLA faltan
la prueba de 12 h y la actualización firmada (pilar 2).

**3. Características que pesan en el negocio.** *Escalabilidad:* la malla se reenruta sola en
9 s (Lab 2) y el puente usa una sesión por nodo, así que el costo crece de forma lineal. Lo que
no escala es la PSK compartida, y pasar de ~20 nodos exige claves por dispositivo (ADR-006), un
costo que va al precio. *Interoperabilidad:* Thread, CoAP, CBOR, DTLS y MQTT son abiertos, y un
OTBR apagado no detiene el riego (Lab 5). Daniela no queda atada a GreenField (§7), lo que
reduce su riesgo de compra y amplía el mercado.

---

## 9. Auditoría de confiabilidad (versión final: Labs 4–8)

| Característica | ¿Atendida? | Cómo (evidencia) | Brechas |
|---|---|---|---|
| **Availability** | **Sí, con simulacros (Labs 4, 5, 7, 8)** | • **Sensor muerto** = 5.03 a los 60 s; **nodo muerto** = silencio y `ResponseTimeout` a los ≈ 83 s (Lab 4).<br>• Con el OTBR apagado, el **riego local sigue** (PUT `2.04`, Lab 5); tras el apagón, la flota vuelve en **31–40 s** (Lab 8).<br>• Watchdog: un firmware colgado vuelve solo en **≈ 97 s**.<br>• Inundación: **0 reinicios**; estrés 20/20 (Lab 8).<br>• Reunión automática a la red al arrancar. | • Tras un reinicio, el tablero tarda **≈ 135 s** en ver el nodo (temporizador de 150 s del puente, ADR-008).<br>• **Arranque en frío y prueba nocturna de 12 h no realizados.**<br>• El puente es un punto único de falla para la **visibilidad**. |
| **Confidentiality** | **Sí (Lab 6)** | • DTLS 1.2 con AES-128-CCM-8 de punta a punta; 5683 cerrado.<br>• Captura sin ningún byte legible (`a1 61 74` ausente).<br>• Cifrado de enlace de Thread en la malla. | • **Del puente en adelante, en claro:** broker anónimo sin TLS y Grafana anónimo (§7).<br>• El patrón de tráfico sigue a la vista.<br>• PSK compartida por toda la finca. |
| **Integrity** | **Sí para el mensaje (Lab 6); parcial para el dato (Lab 4)** | • Etiqueta CCM-8 en cada registro y anti-replay.<br>• Cargas inválidas → `4.00` (Labs 3 y 8).<br>• Plausibilidad: 90 °C y 31,5 °C rechazados (Lab 4). | • Un valor **creíble pero falso** (25,5 °C) pasa.<br>• Offset contra referencia **no medido**.<br>• **Integridad del firmware: sin actualización firmada** (pilar 2, plan abajo).<br>• Dos versiones de Zephyr en el mismo release (ADR-008). |
| **Reliability** | **Sí (Labs 4, 8)** | • 0 % de fallos de lectura con la radio tranquila y ocupada (Lab 4).<br>• Suite de punta a punta **10/10**.<br>• Estrés **100 %** de GET atendidos con 167 ms de promedio.<br>• 0 reinicios no planeados en ≈ 0,8 h observadas (Lab 8). | Prueba de 12 h no realizada; falta probar en campo, con vegetación (Lab 1) |
| **Resilience** | **Sí (Labs 2, 5, 8)** | • La malla se reenruta en 9 s (Lab 2).<br>• Con el OTBR caído, S sigue alcanzable por C (Lab 8).<br>• Particiones separadas se fusionan solas en < 2 s.<br>• El OTBR vuelve solo con `autostart.conf`.<br>• El límite de tasa (`4.29` en la 9.ª) protege al nodo de ráfagas.<br>• Sesiones DTLS que expiran a los 120 s. | • **Tabla de 4 observadores agotable** sin la clave (Lab 7).<br>• El límite de tasa por dirección IP se evade con muchas direcciones.<br>• 4 sesiones DTLS por nodo. |
| **Safety** | **Sí, mostrado (Lab 8)** | • **La válvula se cierra sola** al quedar sin vecinos: `FAILSAFE … closing it` **30,6 s** después de `leader`.<br>• Arranca cerrada.<br>• Orden falsificada rechazada (Lab 6).<br>• Regla de riego sin datos vencidos, diseñada en el Lab 4. | • Tiempo total del corte al cierre **151–196 s**: no se puede afirmar < 180 s, porque lo domina Thread.<br>• El *lease* de 30 min del Lab 3 y la regla de riego siguen sin implementar. |
| **Compliance** | **Parcial** | • Banda ISM de 2,4 GHz con potencias de módulos certificados; canal 25 fuera de las redes Wi-Fi vecinas (ADR-001).<br>• Protocolos estándar del IETF (RFC 7252, 7641, 8949, 6347, 8516).<br>• Claves fuera del repositorio (Lab 8). | • Sin evaluación formal de protección de datos (Ley 1581 de 2012 en Colombia) para la telemetría ni para los datos de la finca.<br>• Retención ilimitada en InfluxDB.<br>• Sin política de divulgación de vulnerabilidades. |

**Pilar 2, actualización de firmware firmada: brecha documentada, con plan.** El Golden Master
v1.0.0 se instala por USB. El plan (ADR-008):
1. MCUboot con dos ranuras (≈ 669 KB por imagen en 4 MB de flash).
2. Imágenes firmadas con ECDSA P-256 y clave privada fuera del repo.
3. Descarga por CoAPS en bloques (RFC 7959) o SMP sobre CoAP.
4. Reversión automática si la imagen nueva no reporta `/sys/health` en 5 min.
5. Prueba de aceptación: actualizar 1 nodo de la finca y verificar que `ver` cambia en
   Grafana sin visita.

La brecha de **detección** que dejó el Lab 6 **quedó cerrada en el Lab 7**: un nodo callado, una
batería baja, una clave probada (71 s) y un reinicio se ven en rojo en el tablero. Lo que quedaba
para el Lab 8 era **actuar sin intervención humana**: watchdog, reunión automática a la red,
válvula a prueba de fallos y límite de tasa.

---

## 10. Construction Viewpoint — Patrón de sistema IoT (Lab 8)

Tabla 12 de ISO/IEC 30141 §6.7, llenada con lo que **se compiló y se flasheó** (v1.0.0), no con
lo que se pensaba construir:

| Patrón de sistema IoT (Tabla 12) | SoilSense v1.0.0 |
|---|---|
| **Componentes y dispositivos IoT** | 2 nodos ESP32-C6 con `lab8_golden` v1.0.0: **north** (S, sonda DS18B20 en GPIO18 y válvula) y **south** (C, temperatura simulada y válvula); el **OTBR** = ESP32-S3-N16R8 con `lab5_border_router` + `autostart.conf` y un ESP32-C6 con `lab5_rcp`; el **portátil de la flota** con Docker (Mosquitto, Telegraf, InfluxDB y Grafana) y el puente `coap_mqtt_bridge.py` |
| **Red digital** | Malla **Thread** 1.1 sobre IEEE 802.15.4 (2,4 GHz, canal 25, red `SoilSense-GFT`) con 6LoWPAN e IPv6 (mesh-local `fde5:…/64`, OMR `fda3:d62e:1c20:1::/64`); **Wi-Fi** 802.11 de 2,4 GHz (hotspot WPA2); NAT64 `/96` hacia el Internet IPv4; MQTT sobre TCP en la red local |
| **Capacidades primarias: observación y control** | **Observación:** temperatura del suelo con el DS18B20, resolución de 0,0625 °C, cada 2 s, con plausibilidad y frescura (Max-Age, 5.03). **Control:** `/act/valve` (`{"v": 0\|1}`, PUT CON idempotente), con cierre automático a los 30 s sin vecinos |
| **Capacidades secundarias: procesamiento, transferencia, almacenamiento** | **Procesamiento:** plausibilidad, frescura, umbral de Observe (0,5 °C) + heartbeat (45 s), límite de tasa y watchdog en el nodo; descifrado y traducción CBOR → JSON en el puente. **Transferencia:** CoAP Observe/CON sobre DTLS en la malla y el Wi-Fi; MQTT hacia el broker. **Almacenamiento:** NVS (dataset Thread) en cada nodo; Wi-Fi y dataset en la flash del OTBR; series de tiempo en InfluxDB |
| **Interfaces: de red, humana, de aplicación** | **De red:** radio 802.15.4 (nodos y RCP), Wi-Fi (S3), UART Spinel a 460 800 bps (S3 ↔ RCP). **Humana:** Grafana (:3000) para Edwin y Gustavo, el tablero de Daniela (:5000) en el celular, la consola serie de cada placa y el LED de rol y válvula. **De aplicación:** CoAPS en el 5684 con `/env/temp`, `/act/valve` y `/sys/health` (contratos CDDL en `docs/api.md`); MQTT con los tópicos `soilsense/<nodo>/{env,health}` en JSON |
| **Complementarias: seguridad, orquestación, gestión** | **Seguridad:** DTLS 1.2 PSK (`TLS_PSK_WITH_AES_128_CCM_8`), cifrado de enlace de Thread (network key), PSK en `secrets.conf` fuera de git, límite de tasa (`4.29`). **Orquestación:** `docker compose` (los 4 servicios de la flota) y la reunión automática a la red. **Gestión:** `/sys/health` con `ver` (OMD), watchdog de 10 s, `autostart.conf` del OTBR y comandos de consola (`health`, `soilsense stats`, `ot …`). **Ausente:** actualización remota firmada (pilar 2) |

---

## Anexo A — Evidencia y reproducibilidad (Lab 1)

| Archivo | Contenido |
|---|---|
| `lab1/logs/dia1_pasillo_ch20_TX0_placaA.log` / `…placaB.log` | Consola completa del día 1 (pasillo). Los datos de B se descartaron (§6.5). |
| `lab1/logs/dia2_patio_ch25_TX0_placaA.log` / `…placaB.log` | Día 2, TX 0: identificadores, barridos, formación de la red, series 1 y 2. |
| `lab1/logs/dia2_patio_ch25_TX20_placaA.log` / `…placaB.log` | Día 2, TX 20. |
| `lab1/datos_lab1.json` | Tablas de datos y resultados de los ajustes. |
| `lab1/scripts/parse.py` | Separa los logs por marcador `#` y extrae los resúmenes de ping y la `neighbor table`. |
| `lab1/scripts/analysis.py` | Ajuste log-distancia, umbral, ganancia TX 20 contra TX 0, intervalos de Wilson, costo. |
| `lab1/scripts/plots.py` | Genera `rssi_vs_log10d.png` y `per_vs_distancia.png`. |

Para regenerarlo todo (desde `firmware/DDR/lab1/`):
`python3 scripts/analysis.py && python3 scripts/plots.py`.

Herramientas: los datos los midió el equipo con las placas. Para procesar los logs, ajustar
los modelos, hacer las gráficas y redactar se usó un asistente de IA (Claude), y el equipo
revisó los resultados contra los logs crudos.

## Anexo B — Evidencia y reproducibilidad (Lab 2)

| Archivo | Contenido |
|---|---|
| `lab2/logs/lab2_A.log` | Consola completa de A (leader): formación de la red, router tables, direcciones, RTT, filtros, corrida invalidada, las 3 corridas del tractor y el cierre. |
| `lab2/logs/lab2_B.log` | Consola de B (relay): unión a la red, direcciones, contadores MAC sin y con filtros, los reingresos después de cada corrida y `ot ipmaddr` como child. |
| `lab2/logs/lab2_C.log` | Consola de C: unión, direcciones, filtro, reingreso después de la desconexión accidental, prueba `routereligible disable` y cierre. |
| `lab2/scripts/tractor.py` | Encuentra las 3 corridas en el log de A, calcula la caída (último/primer `icmp_seq`) y genera la gráfica. |
| `lab2/tractor_runs.json` | Resultados de las corridas (seq, pings perdidos, recuperación, RTT antes y después, líneas del log). |
| `lab2/tractor_rtt.png` | RTT de A→C en las 3 corridas. |

Para regenerarlo (desde `firmware/DDR/lab2/`): `python3 scripts/tractor.py logs/lab2_A.log`.
Firmware: `firmware/lab2_mesh` compilado con
`-DEXTRA_CONF_FILE=usb_console.conf -DEXTRA_DTC_OVERLAY_FILE=usb_console.overlay` para las
tres placas. Las líneas citadas corresponden a la numeración de un editor de texto.

Datos de consumo citados: *ESP32-C6 Series Datasheet* v1.5 (Espressif), Tabla 5-9 (802.15.4
en modo activo: RX 74 mA; TX 119 mA a 0 dBm y 305 mA a 20 dBm) y Tabla 5-11 (modos de bajo
consumo: light-sleep 180 µA, deep-sleep 7 µA).

## Anexo C — Evidencia y reproducibilidad (Lab 3)

| Archivo | Contenido |
|---|---|
| `lab3/logs/lab3_C.log` | Consola de C (cliente/leader): formación de la red, GET, pings, PUT, ejecución de `coap_client.py` (10 GET con RTT), Observe/cancel, Tarea D con `ot uptime`, pings a la válvula dormida, 5 PUT, ejecución del tablero y cierre (`disabled`). |
| `lab3/logs/lab3_S.log` | Consola de S (servidor): cada GET/PUT con código y tamaños en bytes, las 67 notificaciones Observe con su motivo y contadores, la carga inválida (`4.00`), la salida/regreso a la red, el modo SED y `ot ipmaddr`, los PUT duplicados, los PUT del tablero y el cierre. |
| `lab3/dashboard.png` | Tablero CoAP: gráfica de Observe, 30 notificaciones, 263 sondeos evitados, CBOR de 6 B, válvula `open`. |
| `lab3/dashboard_grafica_inicio.png` | Primer pantallazo del tablero (13 notificaciones, 106 sondeos evitados). |

Firmware: `firmware/lab3_coap` compilado con
`-DEXTRA_CONF_FILE=usb_console.conf -DEXTRA_DTC_OVERLAY_FILE=usb_console.overlay` (`build_usb/`).
Herramientas: `tools/coap_client.py` y `tools/dashboard_coap.py` del repositorio del curso.
Contratos: [`docs/api.md`](../../docs/api.md). Las líneas citadas siguen la numeración de un
editor de texto sobre los logs crudos.

## Anexo D — Evidencia y reproducibilidad (Lab 4)

| Archivo | Contenido |
|---|---|
| `lab4/logs/lab4_S.log` | Consola de S: lecturas del DS18B20, `soilsense stats`, el minuto de ruido, el soplido, las tres inyecciones, la pérdida y recuperación del sensor (dos veces), el nodo fuera de la red, los contadores con la radio tranquila y ocupada, el reinicio y el cierre. |
| `lab4/logs/lab4_C.log` | Consola de C: formación de la red, Observe, GET cada 15 s durante la falla (5.03 en hex), `ot uptime` del nodo caído, ejecución del tablero, 1 200 pings a 10/s, GET y Observe después del reinicio y el cierre. |
| `lab4/scripts/sensor_analysis.py` | Extrae las lecturas del log de S, calcula resolución, ruido y la respuesta al soplido, y genera la gráfica. |
| `lab4/sensor_results.json` | Resultados del script. |
| `lab4/ds18b20_ruido_soplido.png` | Gráfica del minuto sin tocar y de la prueba de soplido. |
| `lab4/dashboard_sensor_perdido.png` · `lab4/dashboard_sensor_recuperado.png` | Tablero de Daniela con el sensor desconectado ("Waiting: no fresh reading") y recuperado. |
| `lab4/cableado_1.png` · `lab4/cableado_2.png` | Fotos de la placa S y del cableado de la sonda (rojo → 3V3, negro → GND, amarillo → GPIO18). |

Para regenerar el análisis (desde `firmware/DDR/lab4/`): `python3 scripts/sensor_analysis.py logs/lab4_S.log`.

## Anexo E — Evidencia y reproducibilidad (Lab 5)

| Archivo | Contenido |
|---|---|
| `lab5/logs/lab5_S.log` | Consola de S: unión a la red del OTBR, `ot ipaddr` con y sin OMR, `soilsense stats` (DS18B20), los GET y PUT del tablero (00:11:34–00:12:35), **NAT64** `ot ping 8.8.8.8` (l. 107–119), PUT de C con el OTBR apagado (l. 122) y `leader` a las 00:25:36 |
| `lab5/logs/lab5_C.log` | Consola de la placa en `ttyACM0` del PC de Mateo durante la mudanza a la red del OTBR (arranque con el overlay del DHT22, dataset, `ot netdata show` vacío antes del Wi-Fi) |
| `lab5/logs/lab5_laptop.log` | Portátil: ruta `proto ra`, direcciones de `wlo1`, ping a S, 2 series de 10 GET CoAP, el tablero (6 PUT), ping al OTBR con el ahorro apagado |
| `lab5/04_lab5_dashboard_coap_telefono_ok.jpg` | Tablero en el celular: Observe conectado, `a16174f94ea4`, `Valve: open` (15:36) |
| `lab5/02_lab5_hotspot_vivo_y53s_24ghz.jpg` | Hotspot en 2,4 GHz, WPA2 |
| `lab5/03_lab5_diagnostico_404_ot_coap_conflict.jpg` | Diagnóstico del `4.04` (`ot coap start` en el servidor) |
| `hardware/01_hardware_4_placas_c6_s3.jpg` | Las cuatro placas del banco |

**Dataset activo de la red del OTBR (`ot dataset active -x`):**

```
0e0800000000000100004a0300000f35060004001fffe002087ee766009e7974230708fde59930380c695205104204302050772bb34fc94c7df3671ec00410655d6ebfb252db4bd4b476d4a2ab4e420c0402a0f7f8000300001901025a17030d536f696c53656e73652d474654
```

Decodificado: nombre `SoilSense-GFT` (`03 0d …`), canal 25 (`00 03 00 00 19`), PAN ID
`0x5a17` (`01 02 5a 17`), prefijo mesh-local `fde5:9930:380c:6952::/64` (`07 08 …`) y PAN ID
extendido `7ee766009e797423` (`02 08 …`). El dataset contiene la **network key** (`05 10 …`):
se publica aquí porque la red era de laboratorio y ya fue desmontada. En producción, un dataset
nunca va al repositorio.

**Fuera de los logs de nuestro PC** (consolas de la S3 y de C en el PC de Juan, resumidas en su
bitácora): `ot rcp version`, `ot version`, `wifi status`, `ot br state`, `ot netdata show`,
`ot router table`, `ot child table`, el `ot ping` de C → S y la respuesta de C al PUT con el OTBR
apagado. Las series de Wi-Fi de las 14:31 (7,69 ms) y de las 15:42 (291,8 ms) se transcribieron
de la terminal (se tomaron fuera de `script`).

**Reproducir:** SOP-05 §1–§5, con S compilado desde `firmware/lab4_sensors` con
`-DEXTRA_CONF_FILE=usb_console.conf -DEXTRA_DTC_OVERLAY_FILE="usb_console.overlay;sensors/ds18b20.overlay"`.

## Anexo F — Evidencia y reproducibilidad (Lab 6)

| Archivo | Contenido |
|---|---|
| `lab6/logs/lab6_S.log` y `lab6/logs/lab6_S_consola.txt` | Consola de S con `lab6_secure`: arranque (`CoAPS … UDP 5684`), GET y PUT de C (00:06:59, 00:07:17), los GET del portátil y los 5 PUT del tablero cifrado |
| `lab6/logs/lab6_laptop.log` | 5683 rechazado, CoAPS con la clave del equipo (164 ms, mediana de 36 ms), clave incorrecta (10 s), vuelos `-v`, tablero, sesiones simultáneas |
| `lab6/logs/lab6.pcap` | Captura del Wi-Fi (`udp port 5684`), 9 paquetes |
| `lab6/wireshark_appdata.png` | Wireshark: registro Application Data desplegado (Epoch 1, Length 33) |
| `lab6/logs/lab6_captura_wireshark_terminal.txt` | `tcpdump -nn -r` con los tamaños y la búsqueda de `a1 61 74` (`False`) |

**Pendiente:** la captura del celular con el tablero cifrado (Tarea E).

## Anexo G — Evidencia y reproducibilidad (Lab 7)

| Archivo | Contenido |
|---|---|
| `lab7/logs/lab7_S.log` | Consola de north: `health`, GET y notificaciones de `/sys/health` (43–45 B), los 16 handshakes fallidos de las sondas con clave incorrecta |
| `lab7/logs/lab7_laptop.log` | `GET /sys/health` decodificado, ruta manual, puentes, `mosquitto_sub` |
| `lab7/logs/lab7_drills.log` | `mosquitto_sub -F '%I %t %p'`: reportes de salud con hora; `hsfail` 8 → 12 a las 18:00:00 |
| `lab7/bridge_incidente_observers.txt` | El bucle de re-registro por la tabla de observadores agotada |
| `lab7/05`–`07` | Flota en verde (celular) |
| `lab7/08`, `09` | Simulacro de nodo callado (south en rojo) |
| `lab7/10` | Puente detenido → los dos nodos en rojo |
| `lab7/11`, `12`, `16` | Batería baja (2 895 mV en rojo); uptime que cae por el reinicio |
| `lab7/13`, `14`, `15`, `grafana_hsfail_y_bateria_rojo.png` | `hsfail` 4 y 8 en rojo |
| `lab7/grafana_primera_vista.png` | Primera vista con los dos nodos (portátil) |

**Flota:** `tools/fleet` (`docker compose up -d`). **Puente:**
`python3 tools/coap_mqtt_bridge.py --psk <clave> --node north=<S-omr> --node south=<C-omr>`.

## Anexo H — Evidencia y reproducibilidad (Lab 8)

| Archivo | Contenido |
|---|---|
| `lab8/logs/lab8_e2e.log` | `test_e2e.py` 10/10 y el log del puente durante los simulacros (re-registros, los 26 intentos fallidos, la vuelta tras el apagón) |
| `lab8/logs/lab8_S.log` | Terminal del portátil: `GET /sys/health` con `ver`, suite, puente |
| `lab8/logs/lab8_drills.log` | Reportes de salud con hora de 18:41 a 19:18: el aislamiento, la inundación, los reinicios y el apagón |
| `lab8/logs/lab8_S_consola_e2e.txt` | Consola de S: arranque v1.0.0, watchdog, reunión a la red, `rate_limit … 4.29` (×4), handshakes fallidos |
| `lab8/logs/lab8_e2e_y_bridge.txt` | Copia de la suite y del puente |
| `lab8/17`–`20` | Grafana con v1.0.0, inundación sin reinicios, huella del aislamiento en el RSSI |

**Consolas pegadas en la sesión de trabajo** (válvula a prueba de fallos de S con
`denylist` → `leader` → `FAILSAFE`; `health stall` de C con `rst:0xc (SW_CPU)`; `health stall` de
S): transcritas en §2. El pentest de red falsa y el apagón con GET/PUT locales vienen de la
bitácora de Juan.

**Build reproducible:**

```bash
cd firmware/lab8_golden
cp secrets.conf.example secrets.conf      # CONFIG_LAB_PSK="<clave del equipo>", nunca en git
west build -p always -d build_s -b esp32c6_devkitc/esp32c6/hpcore . -- \
  -DEXTRA_CONF_FILE="usb_console.conf;secrets.conf" \
  -DEXTRA_DTC_OVERLAY_FILE="usb_console.overlay;sensors/ds18b20.overlay"
```

**Pendientes declarados:** arranque en frío en el peor orden, prueba nocturna de 12 h y el video
de demostración de 2 minutos (Tarea E).

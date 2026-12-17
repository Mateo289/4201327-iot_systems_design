# Evidencias Fotográficas y Capturas de Banco — SoilSense (Labs 5–8)

Capturas tomadas desde el teléfono de Teddy (`vivo Y53s`, cliente Web/Grafana sobre `10.227.100.115`) y foto física de las 4 placas del banco (`ESP32-C6` + `ESP32-S3-N16R8`), ordenadas cronológicamente para complementar los logs de consola de Mateo (`DDR.md`).

| Archivo | Lab / Drill | Hora | Qué demuestra |
| :--- | :--- | :---: | :--- |
| `01_hardware_4_placas_c6_s3.jpg` | Banco Físico | Inicial | Las 4 placas reales: `4-NODO-C` (C6 Super Mini), `1-RCP` (C6-WROOM-1), `3-NODO-S` (C6 MAN4) y `2-OTBR-S3` (ESP32-S3-N16R8). |
| `02_lab5_hotspot_vivo_y53s_24ghz.jpg` | Lab 5 (Task B) | 13:49 | Configuración del hotspot Wi-Fi `vivo Y53s` en banda 2.4 GHz WPA2 Personal sin aislamiento AP. |
| `03_lab5_diagnostico_404_ot_coap_conflict.jpg` | Lab 5 (Debug) | 14:35 | Evidencia real del fallo `4.04 Not Found` cuando `ot coap start` quedó activo secuestrando el puerto UDP `5683` de `3-NODO-S`. |
| `04_lab5_dashboard_coap_telefono_ok.jpg` | Lab 5 (Task D) | 15:36 | Dashboard `http://10.227.100.115:5000` en teléfono: `Connected. Receiving CoAP Observe notifications`, CBOR `a16174f94ea4` (`6 B`), **`Valve: open`**. |
| `05_lab7_flota_verde_ambos_nodos.jpg` | Lab 7 (Baseline) | 17:35 | Grafana `http://10.227.100.115:3000`: ambos nodos en **VERDE** (`north 36 s`, `south 24 s`, `hsfail 0 / 0`). |
| `06_lab7_curvas_temp_bateria_baseline.jpg` | Lab 7 (Baseline) | 17:35 | Curvas iniciales `Soil temperature` (`north ~24.1 °C`, `south 24.8–25.4 °C`) y `Battery` (`~3270 mV`), `south Uptime 30 mins`. |
| `07_lab7_rssi_y_tabla_flota_verde.jpg` | Lab 7 (Baseline) | 17:36 | Panel `Link RSSI` (`-41 dBm` north, `-32 dBm` south) y tabla `Fleet` verde. |
| `08_lab7_drill1_nodo_silencioso_rojo_4min.jpg` | Lab 7 (Drill 1) | 17:39 | **Simulacro 1:** al desconectar `south`, cambia a **ROJO (`4 mins`)** mientras `north` sigue **VERDE (`23 s`)**. |
| `09_lab7_drill1_tabla_fleet_rojo_5min.jpg` | Lab 7 (Drill 1) | 17:39 | Tabla `Fleet` confirmando `south 5 mins` **ROJO** frente a `north 36 s` **VERDE**. |
| `10_lab7_diagnostico_bridge_caido_ambos_rojos.jpg` | Lab 7 (§5.8 Q3) | 17:47 | Diagnóstico diferencial: al matar `coap_mqtt_bridge.py` (`17:41`), **ambos** nodos (`north 6 mins`, `south 12 mins`) pasaron a **ROJO** juntos. |
| `11_lab7_drill2_bateria_baja_2895mv_rojo.jpg` | Lab 7 (Drill 2) | 17:52 | **Simulacro 2:** `south` tras `health batt 2900` cae a **`2895 mV` ROJO** en `Fleet`, `north 3266 mV` VERDE. |
| `12_lab7_drill2_curva_bateria_y_drill4_uptime.jpg` | Lab 7 (Drills 2+4) | 17:55 | Curva `Battery` de `south` en zona **ROJA (`< 3000 mV`)** y caída de `Uptime` de `30` a **`11 mins`**. |
| `13_lab7_drill3_hsfail_rojo_north_4.jpg` | Lab 7 (Drill 3) | 17:52 | **Simulacro 3:** primer sondeo `--psk wrong` dispara **`north` `hsfail = 4` ROJO**, `south = 0` VERDE. |
| `14_lab7_drill3_hsfail_rojo_north_8.jpg` | Lab 7 (Drill 3) | 17:55 | Tras segunda corrida `--psk wrong`, **`north` sube a `hsfail = 8` ROJO**, `south = 0` VERDE (`4` intentos por corrida). |
| `15_lab7_drill3_y_drill4_tabla_fleet.jpg` | Lab 7 (Drills 3+4) | 17:55 | Tabla `Fleet`: `failed handshakes 8` ROJO / `37 mins` (`north`) vs `0` VERDE / `11 mins` (`south`). |
| `16_lab7_resumen_bateria_rssi_hsfail_rojo.jpg` | Lab 7 (Cierre) | 17:57 | Resumen simultáneo `Fleet`: `north 3261 mV` VERDE / `-41 dBm` / `hsfail` ROJO + `south 2891 mV` ROJO / `-32 dBm` / `hsfail` VERDE. |
| `17_lab8_golden_v100_en_grafana.jpg` | Lab 8 (`v1.0.0`) | 18:36 | Curvas `Soil temperature` y `Battery` en Grafana con ambos nodos flasheados en `lab8_golden v1.0.0`. |
| `18_lab8_drill4_flood_uptime_0_reboots.jpg` | Lab 8 (Drill 4) | 18:55 | **Drill 4 (Flood):** tras `test_e2e.py` con Bridge activo, **`0` reboots** (`north 29 mins`, `south 42 mins`). |
| `19_lab8_drill4_flood_curvas_continuas.jpg` | Lab 8 (Drill 4) | 18:56 | Curvas continuas `Soil temperature` y `Battery` durante la inundación (`south 42 mins`). |
| `20_lab8_drill3_failsafe_huella_rssi_north.jpg` | Lab 8 (Drills 3+4) | 18:56 | Huella en `Link RSSI` de `north` a las `18:51` (`-66 dBm` durante `denylist` *Fail-Safe*) y retorno inmediato a `-38 dBm`. |

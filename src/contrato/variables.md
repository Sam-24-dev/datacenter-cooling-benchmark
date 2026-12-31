# Tabla de variables

Orden de canales: aire, condensación, suministro, agua. T = 4 pasos por hora.

| Variable | Uso | Unidad | Instante | Disponibilidad | Agregación | Señal del motor |
|---|---|---|---|---|---|---|
| zone | entrada | C | final del subpaso HVAC | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | zone |
| supply | entrada | C | final del subpaso HVAC | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | supply |
| cond_in | entrada | C | final del subpaso HVAC | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | cond_in |
| cond_out | entrada | C | final del subpaso HVAC | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | cond_out |
| inlet | entrada | C | final del paso de zona | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | inlet |
| rh_inlet | entrada | % | final del paso de zona | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | rh_inlet |
| dew | entrada | C | final del paso de zona | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | dew |
| outdoor | entrada | C | final del paso de zona | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | outdoor |
| wetbulb | entrada | C | final del paso de zona | cierre de h, disponible para decidir h+1 | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | wetbulb |
| cpu | entrada | J | final del paso de zona | cierre de h, disponible para decidir h+1 | suma de los 4 pasos | cpu |
| cpu_W | entrada | W | final del paso de zona | cierre de h, disponible para decidir h+1 | suma de los 4 pasos en J / 3600 s | cpu |
| secondary_W | entrada | W | final del subpaso HVAC | cierre de h, disponible para decidir h+1 | suma de los 4 pasos en J / 3600 s | secondary |
| set_air | entrada | C | despues de P_1 | cierre de h, disponible para decidir h+1 | aplicada, media de los 4 pasos | set_air |
| desfase_it | entrada | C | final del paso de zona | cierre de h, disponible para decidir h+1 | media de los 4 IT(k) - suministro(k-1), k = paso de zona; ausente en la hora 1 del episodio | — |
| sup | entrada | NORMAL/PROTECCION/RECUPERACION | final del paso de zona | cierre de h, disponible para decidir h+1 | los 4 valores, sin agregar | — |
| intervenidos | entrada | canales 0-3 | final del paso de zona | cierre de h, disponible para decidir h+1 | union de los 4 pasos | — |
| propuesta | entrada | [kg/s, kg/s, C, C] | cierre de h-1 | cierre de h, disponible para decidir h+1 | la de la hora h, sin limitar | — |
| limitada | entrada | [kg/s, kg/s, C, C] | cierre de h-1 | cierre de h, disponible para decidir h+1 | la de la hora h en binary64, tras rampa y envolvente | — |
| aplicada | entrada | [kg/s, kg/s, C, C] | despues de P_1 | cierre de h, disponible para decidir h+1 | media de los 4 pasos | — |
| limitada_h+1 | candidata | [kg/s, kg/s, C, C] | cierre de h | al decidir h+1; la aplicada de h+1 no se conoce | ninguna | — |
| respuesta.it | respuesta | C | final del paso de zona | cierre de h+1; nunca se entrega al decidir | los 4 valores de h+1 | inlet |
| respuesta.hr | respuesta | % | final del paso de zona | cierre de h+1; nunca se entrega al decidir | los 4 valores de h+1 | rh_inlet |
| respuesta.rocio | respuesta | C | final del paso de zona | cierre de h+1; nunca se entrega al decidir | los 4 valores de h+1 | dew |
| respuesta.suministro | respuesta | C | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | los 4 valores de h+1 | supply |
| respuesta.caudal_torre | respuesta | kg/s | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | los 4 valores de h+1 | pump_flow |
| respuesta.consignas | respuesta | [kg/s, kg/s, C, C] | despues de P_1 | cierre de h+1; nunca se entrega al decidir | las 4 aplicadas de h+1 | — |
| respuesta.zona_max | respuesta | C | maximo de los subpasos HVAC | cierre de h+1; nunca se entrega al decidir | los 4 maximos de h+1 | — |
| respuesta.sup | respuesta | estado | final del paso de zona | cierre de h+1; nunca se entrega al decidir | los 4 estados de h+1 | — |
| respuesta.energia_J.chiller | respuesta | J | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | suma de los 4 pasos de h+1; potencia media = J / 3600 s | chiller |
| respuesta.energia_J.fan | respuesta | J | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | suma de los 4 pasos de h+1; potencia media = J / 3600 s | fan |
| respuesta.energia_J.primary | respuesta | J | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | suma de los 4 pasos de h+1; potencia media = J / 3600 s | primary |
| respuesta.energia_J.secondary | respuesta | J | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | suma de los 4 pasos de h+1; potencia media = J / 3600 s | secondary |
| respuesta.energia_J.condpump | respuesta | J | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | suma de los 4 pasos de h+1; potencia media = J / 3600 s | condpump |
| respuesta.energia_J.tower | respuesta | J | final del subpaso HVAC | cierre de h+1; nunca se entrega al decidir | suma de los 4 pasos de h+1; potencia media = J / 3600 s | tower |
| evap_out | auditoria | C | final del subpaso HVAC | se revisa despues | cada subpaso | evap_out |
| plr | auditoria | - | final del subpaso HVAC | se revisa despues | cada subpaso | plr |
| rh_zone | auditoria | % | final del subpaso HVAC | no figura en la seccion 4: no se entrega | media aritmetica de los 4 pasos; cada paso, media del motor ponderada por duracion | rh_zone |
| utilizacion | prohibida | - | plan Earth | solo en la tabla de auditoria aparte | valor horario | util |
| rh_exterior | prohibida | - | - | nunca | - | — |
| fecha | prohibida | - | - | nunca | - | — |
| hora_del_dia | prohibida | - | - | nunca | - | — |
| dia_de_la_semana | prohibida | - | - | nunca | - | — |
| posicion_anual | prohibida | - | - | nunca | - | — |
| clima | prohibida | - | - | nunca | - | — |
| bloque | prohibida | - | - | nunca | - | — |
| episodio | prohibida | - | - | nunca | - | — |
| pronostico | prohibida | - | - | nunca | - | — |
| datos_futuros | prohibida | - | - | nunca | - | — |

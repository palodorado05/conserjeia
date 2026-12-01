# Modelo financiero — Conserje IA

Generado por `python -m negocio.modelo_financiero`. **MEDIDO** = sale de los logs de la app; **ESTIMACIÓN** = supuesto de `negocio/supuestos.yaml`; **CALCULADO** = combina los anteriores. Escenario principal del plan: **API**.

| Concepto | Valor | Tipo | Nota |
|---|---|---|---|
| Sesiones medidas | 12 | MEDIDO | logs/usage.jsonl, canales chat y correo, qwen3:8b |
| Tokens de entrada por sesión (media / mediana) | 1627 / 1435 | MEDIDO |  |
| Tokens de salida por sesión (media / mediana) | 653 / 564 | MEDIDO | incluye razonamiento (think) |
| Llamadas al modelo por sesión | 3.7 | MEDIDO |  |
| Fracción cacheada | 0 % | MEDIDO | Ollama no la informa; con API el system prompt sería cacheable (Tema A) |
| Segundos de modelo por sesión (portátil/CPU) | 169.4 s | MEDIDO |  |
| Sesiones por comunidad y mes | 45 | ESTIMACIÓN | 30 viviendas × 1.5 |
| Coste por sesión con API | 0.450 céntimos | CALCULADO | Claude Haiku 4.5 por API (precio de la tabla del Tema A, 2-oct-2026): C = p_in·t_in + p_out·t_out |
| Coste del modelo por comunidad y mes con API | 0,20 € | CALCULADO |  |
| Factura de la GPU al mes | 548 € | ESTIMACIÓN | NVIDIA L4 24 GB (nube, bajo demanda): 0.75 €/h × 730 h |
| VRAM necesaria (fórmula del Tema A) | 15.0 GB de 24 | CALCULADO | 8.2·0.5·(1+0.15) + 0.32·8·4 |
| Capacidad de una GPU | 248.273 sesiones/mes | CALCULADO | 21 s por sesión en GPU, concurrencia 4, uso 50% |
| Punto de equilibrio API ↔ servidor (N*) | 121.629 sesiones/mes ≈ 2.703 comunidades | CALCULADO | N* = coste del servidor ÷ coste por consulta (Tema A) |
| Precio por comunidad y mes | 19 € | ESTIMACIÓN |  |
| Costes fijos al mes sin personal ni GPU | 600 € | ESTIMACIÓN |  |
| Personal: 1/4 de perfil MLOps | 1.139 € | ESTIMACIÓN | presupuesto de referencia del Tema B (1.238 USD/mes) |
| Coste de construcción con Claude Code (Opus 5.5) | 20,76 € | MEDIDO | logs/coste_construccion.json |
| Inversión antes del primer euro de ingreso | 3.021 € | CALCULADO | construcción + legal, marca y piloto |
| [API] Punto de equilibrio | 93 comunidades | CALCULADO | (fijos + personal + GPU) ÷ margen por comunidad |
| [API] Margen de contribución por comunidad | 18,80 € (98,9%) | CALCULADO |  |
| [API] Primer mes con beneficio · mes en que se recupera la inversión | mes 13 · mes 27 | CALCULADO |  |
| [API] Dinero que hay que poner (peor momento de caja) | 17.158 € | CALCULADO |  |
| [API] Caja acumulada a 36 meses | 25.902 € | CALCULADO |  |
| [API] ROI a 3 años (caja final ÷ capital puesto) | 1,5x | CALCULADO |  |
| [API] Si el proveedor sube un 50 %: punto de equilibrio | 94 comunidades | CALCULADO |  |
| [API] Coste total por comunidad (mes 36) · si crecemos 10× | 8,22 € · 3,12 € | CALCULADO |  |
| [API] Parte fija del coste (mes 36) | 69% | CALCULADO | (fijos + personal + GPU) ÷ coste total |
| [Servidor GPU] Punto de equilibrio | 121 comunidades | CALCULADO | (fijos + personal + GPU) ÷ margen por comunidad |
| [Servidor GPU] Margen de contribución por comunidad | 19,00 € (100,0%) | CALCULADO |  |
| [Servidor GPU] Primer mes con beneficio · mes en que se recupera la inversión | mes 16 · mes 34 | CALCULADO |  |
| [Servidor GPU] Dinero que hay que poner (peor momento de caja) | 24.471 € | CALCULADO |  |
| [Servidor GPU] Caja acumulada a 36 meses | 7.453 € | CALCULADO |  |
| [Servidor GPU] ROI a 3 años (caja final ÷ capital puesto) | 0,3x | CALCULADO |  |
| [Servidor GPU] Si el proveedor sube un 50 %: punto de equilibrio | 135 comunidades | CALCULADO |  |
| [Servidor GPU] Coste total por comunidad (mes 36) · si crecemos 10× | 9,80 € · 3,09 € | CALCULADO |  |
| [Servidor GPU] Parte fija del coste (mes 36) | 76% | CALCULADO | (fijos + personal + GPU) ÷ coste total |

Flujo mensual de los dos escenarios: `negocio/salida/flujo_36_meses.csv`.

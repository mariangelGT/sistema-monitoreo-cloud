# 5. Conclusiones

Cada conclusión responde a uno de los objetivos específicos de la sección 2, con su criterio de cumplimiento y la evidencia de la sección 4 que lo respalda. Al final se plantea cómo podría crecer el sistema.

> **Estado del borrador.** Las conclusiones 5.1 a 5.5 se completan con los resultados de la Fase 3. Cada una indica qué dato la decide y dónde está su evidencia. La sección 5.6 (escalabilidad) no depende de las pruebas y está redactada.

---

## 5.1 OE1 — Despliegue de la infraestructura

**Criterio:** los 7 contenedores en ejecución, consumo total ≤ 848 MB y solo los puertos 22, 3000 y 8080 abiertos en el NSG.

**Evidencia:** Figuras 4.1 y 4.2 (VM y NSG), 4.3 y 4.6 (consumo), la tabla de consumo de 4.2 y la comprobación de puertos desde Internet (4.2).

**Resultado:**

- **Superficie de red: cumplido.** Desde Internet solo responden Grafana (3000) y la app (8080); los cinco puertos internos no responden (4.2, "Superficie de red comprobada desde Internet").
- **Memoria:** [PENDIENTE: memoria total medida del stack frente a 848 MB]

**Conclusión:** [PENDIENTE] *Guía de redacción:* afirmar si el stack completo cupo en una VM pequeña (B2als v2, 4 GiB) dentro de su presupuesto, cuánto margen quedó y qué significa: un sistema de monitoreo completo puede operar con pocos recursos si se fijan versiones y límites de memoria. La superficie de red mínima ya está comprobada dos veces: en la configuración (Figura 4.2, solo tres reglas de entrada) y en la práctica (4.2, ningún puerto interno responde desde Internet).

## 5.2 OE2 — Recolección de métricas

**Criterio:** los 4 targets en `up = 1`, con un intervalo de 15 s.

**Evidencia:** Figura 4.5 (targets) y `targets.txt`.

**Resultado:** [PENDIENTE: ¿los 4 en UP?]

**Conclusión:** [PENDIENTE] *Guía de redacción:* explicar que el modelo *pull* centraliza la recolección en Prometheus: cada componente solo expone un endpoint HTTP y Prometheus decide cuándo consultarlo. La métrica `up` sale gratis de ese modelo: si un target no responde, Prometheus lo sabe sin que el target tenga que avisar. Esa es la base de la alerta de caída.

## 5.3 OE3 — Visualización

**Criterio:** dashboard cargado sin configuración manual, refresco de 10 s y paneles de CPU, memoria, swap, disco, red, contenedores y disponibilidad.

**Evidencia:** Figuras 4.4, 4.6, 4.7 y 4.15.

**Resultado:** [PENDIENTE: ¿el dashboard apareció solo al arrancar Grafana? ¿Todos los paneles con datos?]

**Conclusión:** [PENDIENTE] *Guía de redacción:* destacar que el aprovisionamiento como código (datasource y dashboard en archivos del repositorio) hace que el panel sea reproducible: si se recrea la VM, Grafana arranca con todo configurado. Mencionar que dibujar los umbrales de alerta como líneas en los gráficos permite ver en el mismo panel por qué se disparó una alerta.

## 5.4 OE4 — Detección y notificación dual

**Criterio:** en los 3 escenarios llega la alerta a Telegram y a Discord, y al terminar la falla llega el *resolved* en ambos.

**Evidencia:** Figuras 4.8 a 4.14, tabla de tiempos y conteo de notificaciones de 4.2.

**Resultado:** [PENDIENTE: ¿3 de 3 escenarios con alerta y resolved en ambos canales? Tiempo medido de detección de la caída frente al rango teórico de 25 a 55 s]

**Conclusión:** [PENDIENTE] *Guía de redacción:* concluir sobre la confiabilidad del aviso (cuántas notificaciones se enviaron y si alguna falló) y sobre el tiempo de reacción. Explicar el compromiso entre rapidez y falsas alarmas: un `for` más corto avisa antes, pero también se dispara con picos momentáneos.

## 5.5 Conclusión general

[PENDIENTE: redactar cuando estén 5.1 a 5.4] *Guía de redacción:* en un párrafo, responder al objetivo general: si se logró un sistema de monitoreo y alerta temprana en la nube que detecta fallas y sobrecargas y avisa por dos canales a la vez. Mencionar el enfoque *Cloud-First, Local-Light* (todo corrió en Azure y los equipos locales solo accedieron por SSH y navegador) y la lección más importante de la sección 4.2.

---

## 5.6 Escalabilidad y mejoras futuras

El sistema actual vigila **una VM y una aplicación** con configuración estática. Para un entorno real con más servidores y más exigencia, estas serían las siguientes evoluciones, ordenadas de menor a mayor esfuerzo.

**Seguridad (mejoras inmediatas)**
- **Restringir SSH a IPs conocidas.** Hoy la regla del puerto 22 acepta cualquier origen (Figura 4.2). Limitarla a la IP del administrador, o usar **Azure Bastion**, elimina la exposición más evidente.
- **HTTPS para Grafana.** Grafana se sirve por HTTP en el puerto 3000. Ponerlo detrás de un proxy inverso con certificado (el mismo Caddy obtiene certificados de forma automática) protege la contraseña de acceso en tránsito.
- **Cerrar la API de administración de Caddy.** Para exponer sus métricas, Caddy escucha su API de administración en `:2019` dentro de la red Docker. Cualquier contenedor de esa red podría reconfigurarlo. Separar las métricas en su propio puerto y dejar la API solo en `localhost` elimina ese riesgo.
- **Secretos en un gestor.** Mover el token de Telegram, el webhook de Discord y la contraseña de Grafana del archivo `.env` a **Azure Key Vault** evita que existan como texto plano en la VM y permite rotarlos sin tocarla.

**Más servidores**
- **Descubrimiento automático de targets.** Prometheus hoy tiene los 4 targets escritos a mano (`static_configs`). Con `azure_sd_configs` puede descubrir solo las VMs de una suscripción o un grupo de recursos y empezar a vigilarlas apenas se crean, sin editar la configuración.
- **Un Node Exporter por VM**, agrupando paneles y alertas por instancia. Las reglas actuales ya se evalúan por instancia (la de CPU agrupa con `avg by(instance)` y la de memoria compara cada instancia por separado), así que funcionan sin cambios con varias máquinas y la alerta indica cuál es la afectada.

**Más tiempo de historia y más disponibilidad**
- **Retención larga.** Prometheus está configurado para guardar 7 días en el disco de la VM (`--storage.tsdb.retention.time=7d`). Con `remote_write` hacia un almacenamiento externo (Thanos, Grafana Mimir o el **servicio administrado de Prometheus de Azure Monitor**) se conserva la historia aunque se pierda la VM.
- **Alta disponibilidad.** Dos réplicas de Prometheus y un clúster de Alertmanager (los nodos se coordinan entre sí para no duplicar avisos) evitan que la caída de una sola máquina deje al equipo sin alertas. Hoy, si la VM cae, el sistema de monitoreo cae con ella y nadie recibe aviso: esa es su principal limitación.
- **Vigilancia desde fuera.** Un *Blackbox Exporter* o una prueba sintética desde otra región comprobaría la app como la ve un usuario en Internet, y detectaría también una caída de la VM completa.

**Automatización**
- **Infraestructura como código.** Crear la VM, el NSG y la IP con **Bicep** o **Terraform**, y ejecutar `setup-azure-vm.sh` con *cloud-init* al primer arranque, permitiría recrear todo el entorno con un solo comando.
- **Despliegue continuo.** El CI ya valida las configuraciones en cada PR. El siguiente paso es que, al fusionar en `main`, un flujo despliegue los cambios en la VM automáticamente.

**Servicios administrados (alternativa)**
- Azure ofrece **Azure Managed Grafana** y el **servicio administrado para Prometheus**, que eliminan el mantenimiento de la VM a cambio de un costo mensual mayor. Para este proyecto académico, una VM pequeña con contenedores permitió entender y controlar cada pieza; en producción, la decisión depende de cuánto cuesta operar la VM frente al precio del servicio administrado.

# 5. Conclusiones

Cada conclusión responde a uno de los objetivos específicos de la sección 2: su criterio de cumplimiento, el resultado medido y lo que se concluye. Al final se plantea cómo podría crecer el sistema.

| Objetivo | Resultado |
| :--- | :--- |
| OE1: Desplegar la infraestructura | ✅ Cumplido |
| OE2: Recolectar métricas | ✅ Cumplido |
| OE3: Visualizar el estado | ✅ Cumplido |
| OE4: Detectar y notificar | ✅ Cumplido |

---

## 5.1 OE1: Despliegue de la infraestructura

**Criterio:** 7 contenedores en ejecución, consumo total ≤ 848 MB y solo los puertos 22, 3000 y 8080 abiertos.

**Resultado: cumplido.**
- **Contenedores:** los 7 se ejecutaron en la VM B2als v2 de Azure.
- **Memoria:** el stack usó **164 MiB en reposo (19 % del presupuesto)** y 230 MiB después de las pruebas (27 %).
- **Red:** desde Internet solo respondieron Grafana y la aplicación (Figura 4.2 y la tabla de puertos de 4.2).

**Conclusión:** un sistema de monitoreo completo puede operar en una VM pequeña y económica si cada servicio tiene una versión fija y un límite de memoria. Esos límites no fueron un obstáculo: sobró más del 70 % del presupuesto, así que la VM podría vigilar más servicios sin cambiar de tamaño. La superficie de red mínima se comprobó dos veces: en la configuración del NSG y en la práctica, con ningún puerto interno visible desde fuera.

## 5.2 OE2: Recolección de métricas

**Criterio:** los 4 targets en `up = 1`, con un intervalo de 15 s.

**Resultado: cumplido.** Los cuatro targets aparecieron en **UP** y sin errores, y ningún último scrape superaba los 15 s (Figura 4.4).

**Conclusión:** el modelo *pull* centraliza la recolección en Prometheus. Cada componente solo publica sus métricas en una dirección HTTP, y Prometheus decide cuándo leerlas. Ese modelo da gratis la métrica `up`: si un componente no responde, Prometheus lo sabe sin que nadie le avise. En eso se basa la alerta de caída de la aplicación.

## 5.3 OE3: Visualización

**Criterio:** dashboard cargado sin configuración manual, refresco de 10 s y paneles del estado de la VM, los contenedores y la aplicación.

**Resultado: cumplido.**
- **Carga:** el dashboard apareció al iniciar Grafana, dentro de la carpeta "Monitoreo Cloud", sin importarlo a mano.
- **Refresco:** cada 10 s.
- **Contenido:** mostró en vivo cada prueba (Figuras 4.3, 4.5, 4.7 y 4.13).
- **Idiomas:** además se creó una versión en inglés, accesible con el botón "English".

**Conclusión:** definir el datasource y el dashboard como archivos del repositorio hace que el panel sea reproducible: si se recrea la VM, Grafana arranca ya configurado. Dibujar los umbrales de las alertas como líneas discontinuas fue muy útil en las pruebas, porque en el mismo gráfico se ve cuándo y por qué se dispara cada alerta.

## 5.4 OE4: Detección y notificación dual

**Criterio:** en los 3 escenarios llega la alerta a Telegram y a Discord y, al terminar la falla, el aviso de recuperación en ambos.

**Resultado: cumplido en los 3 escenarios.**
- **Avisos:** CPU, memoria y caída de la app generaron su alerta y su recuperación en los dos canales (Figuras 4.6, 4.8, 4.9, 4.11 y 4.12).
- **Confiabilidad:** Alertmanager registró 6 notificaciones enviadas por canal y 0 fallidas.
- **Tiempos:** cada alerta se disparó al cumplirse exactamente su `for`, y el aviso llegó en el mismo minuto.

**Conclusión:** el sistema avisa de forma rápida y confiable, y lo hace por dos canales independientes: si uno falla, el otro sigue funcionando. Las pruebas también mostraron el compromiso entre rapidez y falsas alarmas. Un `for` más corto avisaría antes, pero durante el estrés de memoria hubo picos breves sobre el umbral que, gracias a la espera de 30 s, no generaron avisos innecesarios.

## 5.5 Conclusión general

Se logró instalar, configurar y validar en Microsoft Azure un sistema de monitoreo y alerta temprana que:
- detecta caídas y sobrecargas de una VM y de su aplicación web;
- las muestra en tiempo real en Grafana;
- avisa simultáneamente por Telegram y Discord, incluyendo cuándo se resuelve cada problema.

Todo corrió en la nube, bajo el enfoque *Cloud-First, Local-Light*: los equipos de los integrantes solo accedieron por SSH y por navegador. Para acercar la solución a un entorno de operación real y facilitar su gestión diaria, se incorporaron además:
- un asistente que responde consultas en Telegram y Discord;
- mensajes bilingües;
- una alerta predictiva de disco;
- validaciones automáticas en cada cambio del repositorio.

Además, se cuidó especialmente la experiencia de uso para que el sistema resulte amigable y fácil de entender por quienes lo operen o consulten: alertas redactadas en lenguaje claro, paneles visuales con colores y umbrales explícitos en Grafana, y comandos intuitivos (`/estado`, `/alertas`, `/ayuda`) en Telegram y Discord.

La lección principal es que el monitoreo no se limita a instalar herramientas: hay que decidir cuánto tiempo debe durar un problema para avisar, qué se expone a Internet y cómo se protegen los secretos. Esas decisiones son las que hacen que una alerta sea útil y no ruido.

En el plano profesional, este proyecto refleja prácticas reales de equipos de DevOps, SRE e ingeniería *cloud*, donde la observabilidad y la alerta temprana sostienen la continuidad operativa y los acuerdos de nivel de servicio (SLA). Como futuros ingenieros informáticos, nos prepara para diseñar sistemas no solo funcionales, sino operables, seguros y mantenibles en producción.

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

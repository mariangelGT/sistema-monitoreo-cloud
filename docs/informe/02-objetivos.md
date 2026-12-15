# 2. Objetivos

## 2.1 Objetivo general

Instalar, configurar y validar en Microsoft Azure un sistema de monitoreo y alerta temprana en tiempo real basado en contenedores Docker, Prometheus, Grafana y Alertmanager, capaz de detectar fallas y sobrecargas de una máquina virtual y de su aplicación web, y de notificarlas simultáneamente por Telegram y Discord.

## 2.2 Objetivos específicos

Cada objetivo tiene un criterio de cumplimiento verificable. Las conclusiones (sección 5) responden uno a uno a estos cuatro objetivos.

| # | Objetivo específico | Criterio de cumplimiento (cómo se mide) |
| :- | :--- | :--- |
| **OE1** | **Desplegar la infraestructura** en una VM Ubuntu Server 24.04 LTS de Azure con los 7 servicios del stack (6 de monitoreo y el asistente de Telegram) en contenedores Docker de versión fija, dentro de un presupuesto de memoria y con una superficie de red mínima. | Los 7 contenedores en ejecución; consumo total del stack **≤ 848 MB** (límites `mem_limit`); el firewall (NSG) abre solo **22, 3000 y 8080**, y Prometheus (9090) y Alertmanager (9093) solo son accesibles por túnel SSH. |
| **OE2** | **Recolectar métricas** del host, de los contenedores y de la aplicación objetivo mediante el modelo *pull* de Prometheus. | Los **4 targets** (`prometheus`, `node_exporter`, `cadvisor`, `app_objetivo`) en estado `up = 1`, con un intervalo de recolección de **15 s**. |
| **OE3** | **Visualizar el estado del sistema** en un dashboard de Grafana aprovisionado automáticamente al arrancar. | El dashboard se carga sin configuración manual, se refresca cada **10 s** y muestra CPU, memoria, swap, disco, red, consumo por contenedor y disponibilidad de la aplicación, accesible desde `http://<IP_AZURE>:3000`. |
| **OE4** | **Detectar y notificar** tres escenarios de falla de forma simultánea en dos canales, incluyendo la recuperación. | Para cada escenario —caída de la app (**15 s**), CPU **> 75 %** (**30 s**) y memoria **> 80 %** (**30 s**)— llega la alerta a **Telegram y Discord**, y al terminar la falla llega el mensaje **Resolved** en ambos. |

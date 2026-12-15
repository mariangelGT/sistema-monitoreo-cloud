# 1. Preliminares

## 1.1 Portada

<div align="center">

**Universidad Católica Andrés Bello**

Facultad de Ingeniería
Escuela de Ingeniería Informática

**Computación en la Nube**
Sección 001 · NRC 15660

---

# Instalación, configuración y validación de un sistema de monitoreo y alerta temprana en la nube

*Microsoft Azure · Docker · Prometheus · Grafana · Alertmanager*

---

**Integrantes**
David Crespo
Mariangel Goncalves

**Profesor**
Jhoberth Bravo

Caracas, 15 de diciembre de 2026

</div>

---

## 1.2 Índice

1. Preliminares
   - 1.1 Portada
   - 1.2 Índice
   - 1.3 Introducción
2. Objetivos
   - 2.1 Objetivo general
   - 2.2 Objetivos específicos
3. Diagramas
   - 3.1 Arquitectura de la solución en Azure
   - 3.2 Flujo Pull de métricas
   - 3.3 Pipeline dual de alertas (Telegram + Discord)
   - 3.4 Asistente de monitoreo en Telegram y Discord (ChatOps)
4. Impresiones
   - 4.1 Impresiones de pantalla comentadas
   - 4.2 Impresiones técnicas y análisis de resultados
5. Conclusiones
   - 5.1 OE1: Despliegue de la infraestructura
   - 5.2 OE2: Recolección de métricas
   - 5.3 OE3: Visualización
   - 5.4 OE4: Detección y notificación dual
   - 5.5 Conclusión general
   - 5.6 Escalabilidad y mejoras futuras
6. Demo funcional
   - 6.1 Guion de 5 minutos
   - 6.2 Anexo de configuraciones clave

---

## 1.3 Introducción

Un servicio desplegado en la nube puede fallar sin que nadie lo note hasta que un usuario se queja. El **monitoreo** reduce ese tiempo: recoge de forma continua datos numéricos sobre el estado de la infraestructura y de las aplicaciones (uso de CPU, memoria, disco, red, disponibilidad), los guarda como series de tiempo, los muestra en paneles y avisa a las personas responsables cuando un valor cruza un umbral definido.

En los entornos **Cloud-Native**, donde las aplicaciones corren en contenedores que se crean y destruyen con facilidad, este trabajo lo hace una cadena de herramientas especializadas. **Prometheus** consulta periódicamente a cada componente un endpoint HTTP de métricas (modelo *pull*), almacena los valores en su base de datos de series de tiempo y evalúa reglas de alerta escritas en PromQL. **Grafana** convierte esas series en paneles visuales. **Alertmanager** recibe las alertas que Prometheus dispara, las agrupa y las envía a los canales de notificación. Los *exporters* —**Node Exporter** para el sistema operativo y **cAdvisor** para los contenedores— traducen el estado del host y de Docker al formato que Prometheus entiende.

Este proyecto instala, configura y valida esa cadena completa sobre una máquina virtual **Ubuntu Server 24.04 LTS** en **Microsoft Azure** (suscripción *Azure for Students*). Todos los servicios se ejecutan como contenedores Docker con versiones fijas y límites de memoria, bajo el enfoque **Cloud-First, Local-Light**: nada se ejecuta en los equipos de los integrantes, que solo acceden a la VM por SSH o por navegador. Como carga a vigilar se usa una aplicación web ligera (Caddy) que expone sus propias métricas, y las alertas se notifican **simultáneamente por Telegram y Discord**, incluyendo el aviso de recuperación cuando el problema se resuelve.

Para validar el sistema se provocan tres escenarios controlados —la caída de la aplicación, una carga alta de CPU y una carga alta de memoria con `stress-ng`— y se comprueba que cada uno se refleje en los paneles de Grafana y genere la notificación correspondiente en ambos canales.

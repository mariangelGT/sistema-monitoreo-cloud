# Informe final — Índice de trabajo

Borrador del informe en las **6 secciones oficiales** (`AGENTS.md` §6), un archivo por sección.
Los datos que solo se obtienen en la VM de Azure (los aporta el Integrante A) se marcan como `[PENDIENTE: dato de A]`. No se inventan métricas, tiempos ni capturas.

| # | Sección | Archivo | Redacta | Aporta | Estado |
| :- | :--- | :--- | :--- | :--- | :--- |
| 1 | Preliminares | [`01-preliminares.md`](./01-preliminares.md) | B | A: datos institucionales | Borrador |
| 2 | Objetivos | [`02-objetivos.md`](./02-objetivos.md) | B | A: revisión | Borrador |
| 3 | Diagramas | [`03-diagramas.md`](./03-diagramas.md) | B | A: validar contra la VM | Borrador |
| 4 | Impresiones | [`04-impresiones.md`](./04-impresiones.md) | A | B: redacción y análisis | Borrador; faltan capturas y datos de la Fase 3 |
| 5 | Conclusiones | [`05-conclusiones.md`](./05-conclusiones.md) | B | A: revisión | Borrador; 5.1–5.5 tras la Fase 3 |
| 6 | Demo funcional | [`06-demo-funcional.md`](./06-demo-funcional.md) | A | B: propuesta de guion | Propuesta de B, A la ajusta tras el ensayo |
| 6 (anexo) | Anexo de configuraciones | [`06-anexo-configuraciones.md`](./06-anexo-configuraciones.md) | B (generado) | A: fragmento de `docker-compose.yml` | Se genera con `generar_anexo.py` |

Para la Fase 3: [`guia-mediciones-fase3.md`](./guia-mediciones-fase3.md) explica qué capturas tomar y qué comandos correr en la VM para obtener los datos de las secciones 4, 5 y 6.

## Diagramas como imagen

La carpeta [`diagramas/`](./diagramas/) tiene los cinco diagramas de la sección 3 en tres formatos:

- `.png`, para pegar en Word o en una presentación;
- `.svg`, en vector, para que no pierda nitidez al imprimir;
- `.excalidraw`, editable en [excalidraw.com](https://excalidraw.com).

La fuente es el `.mmd`, que es el mismo Mermaid de `03-diagramas.md`.

> Los diagramas de flujo y de secuencia (3.1, 3.2 y 3.4) se pueden editar caja por caja en Excalidraw. Los de estados y del pipeline (3.3a y 3.3b) se abren como una sola imagen: se pueden mover y anotar, pero no editar caja por caja.

[`figuras/`](./figuras/) tiene las capturas que usa el informe cuando hace falta una versión distinta a la de `docs/evidencias/`. Por ejemplo, las figuras 4.1 y 4.2 llevan tapados la IP pública, el ID de la suscripción y la cuenta.

## Cómo imprimir

1. **Actualizar el anexo** cuando cambie alguna configuración: `python docs/informe/generar_anexo.py`. Si el anexo quedó desactualizado, la CI muestra un aviso, pero no falla. En cuanto `docker-compose.yml` esté en `main`, el anexo lo incluye solo al regenerarlo.
2. **Unir las secciones** en un solo Markdown:
   - Borrador, con cada `[PENDIENTE]` resaltado en amarillo y un recuadro en cada captura que falta: `python docs/informe/generar_informe.py`.
   - Versión final, que se niega a generarse si queda algún `[PENDIENTE]` o falta una imagen: `python docs/informe/generar_informe.py --final`.
3. **Convertir a PDF** tamaño carta. Con la herramienta `make-pdf` de gstack (los diagramas Mermaid salen en vector):
   ```bash
   pdf generate <salida>/informe-completo.md informe.pdf --page-size letter --margins 2.5cm --no-confidential
   ```
   Agregar `--watermark BORRADOR` mientras no sea la versión final. Sin esa herramienta, cualquier conversor de Markdown que entienda Mermaid sirve, o se pegan los `.png` de `diagramas/`.

Al unir las secciones, la portada pasa a ser una página propia y el anexo se numera como 6.2.

## Pendientes abiertos

- [x] Datos institucionales de la portada (#17, #19). Falta decidir si la fecha queda en el 15 de diciembre o en la fecha real de entrega (31 de diciembre).
- [ ] Mediciones reales de la VM para las secciones 4 y 5 (consumo en reposo, tiempos de alerta, capturas).
- [x] `docker-compose.yml` en el anexo (6.A.4), incluido el asistente.
- [ ] Ensayar el guion de la demo (6.1) con cronómetro y ajustar los tiempos con los medidos en la Fase 3.
- [ ] Confirmar en la Fase 3 que `STRESS_VM_BYTES=85%` (valor por defecto del script) lleva la RAM por encima del 80 %.

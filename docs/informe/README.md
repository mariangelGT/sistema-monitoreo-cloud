# Informe final — Índice de trabajo

Borrador del informe en las **6 secciones oficiales** (`AGENTS.md` §6), un archivo por sección.
Los datos que solo se obtienen en la VM de Azure (los aporta el Integrante A) se marcan como `[PENDIENTE: dato de A]`. No se inventan métricas, tiempos ni capturas.

| # | Sección | Archivo | Redacta | Aporta | Estado |
| :- | :--- | :--- | :--- | :--- | :--- |
| 1 | Preliminares | [`01-preliminares.md`](./01-preliminares.md) | B | A: datos institucionales | Borrador |
| 2 | Objetivos | [`02-objetivos.md`](./02-objetivos.md) | B | A: revisión | Borrador |
| 3 | Diagramas | [`03-diagramas.md`](./03-diagramas.md) | B | A: validar contra la VM | Borrador |
| 4 | Impresiones | `04-impresiones.md` | A | B: redacción y análisis | Tras la Fase 3 |
| 5 | Conclusiones | `05-conclusiones.md` | B | A: revisión | Tras la Fase 3 |
| 6 | Demo funcional | `06-demo-funcional.md` | A | B: anexo de configuraciones | Tras la Fase 3 |
| 6 (anexo) | Anexo de configuraciones | [`06-anexo-configuraciones.md`](./06-anexo-configuraciones.md) | B | A: fragmento de `docker-compose.yml` | Borrador |

Para la Fase 3: [`guia-mediciones-fase3.md`](./guia-mediciones-fase3.md) explica qué capturas tomar y qué comandos correr en la VM para obtener los datos de las secciones 4, 5 y 6.

## Pendientes abiertos

- [ ] Datos institucionales de la portada (escuela, sección, profesor, nombres completos, fecha de entrega).
- [ ] Mediciones reales de la VM para las secciones 4 y 5 (consumo en reposo, tiempos de alerta, capturas).
- [ ] Fragmento de `docker-compose.yml` para el anexo (sección 6.A.4), cuando esté en `main`.
- [ ] Valor de `STRESS_VM_BYTES` usado en la prueba de memoria (la VM tiene 4 GiB; con `400M` no se alcanza el 80%).

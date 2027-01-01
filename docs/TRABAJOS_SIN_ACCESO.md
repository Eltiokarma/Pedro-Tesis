# Trabajos publicados que no se pudieron leer desde aquí

Lista de los artículos que harían falta para cerrar tareas abiertas y que el
entorno de trabajo no pudo abrir. La idea es que se bajen **de una sentada**, con
un acceso institucional, en vez de ir uno por uno cada vez que una tarea se
topa con el mismo muro.

**Van ordenados por lo que desbloquean frente a lo que cuesta conseguirlos.** Los
tres primeros no piden acceso institucional: uno cuesta una suscripción de 99
centavos, otro es dato público de un regulador y el tercero una cuenta gratuita.
Entre los tres desbloquean el costo de capital y el de operación de los 68
ejemplos. Del cuarto en adelante sí hacen falta artículos de revista.

Cada entrada dice la referencia completa, qué tarea desbloquea, qué dato hace
falta exactamente y por dónde se intentó. **Lo que ya se consiguió de cada uno
está anotado**, para no volver a buscarlo.

Última revisión: 2027-01-01.

---

## 1. Los promedios anuales del CEPCI de 2024 y de 2025

> **Jenkins, S. (2026).** «Inflationary pressures push 2025 CEPCI annual average
> higher than 2024». *Chemical Engineering*, 2 de abril de 2026 (modificado el 16
> de abril). chemengonline.com.

**Desbloquea:** el costo de capital de **los 68 ejemplos a la vez**. Hoy todos
corren clavados al índice de 2023, con warning, porque es el último valor anual
que hay cargado.

**Qué dato hace falta:** el promedio anual del CEPCI de **2024** y el de **2025**,
los dos números.

**Lo que cuesta:** no es acceso institucional. La revista ofrece suscripción por
99 centavos. Es, de lejos, lo más barato de esta lista y lo que más desbloquea.

**Lo que ya se consiguió, de lo abierto:** una sola cifra, que el promedio anual
de 2025 quedó **1,6 % por encima del de 2024**, y que con eso revierte dos años
seguidos de bajadas.

**Por qué no se deriva.** Se podría intentar: 797,9 es el oficial de 2023, «dos
años de bajadas» dice que el de 2024 está por debajo, y el de 2025 sería el de
2024 por 1,016. Pero sin el valor de 2024 no sale ninguno de los dos, y rellenar
el hueco con una cuenta hecha sobre un resumen es exactamente lo que costó el
ΔfH° de la aspirina, que estuvo 26,2 kJ/mol fuera durante meses. Queda como dato
que falta.

**Por dónde se intentó:** la propia página de la revista, que muestra el resumen
y pide cuenta para el resto.

---

## 2. Los precios peruanos de electricidad y de gas natural

> **Osinergmin, Gerencia de Regulación de Tarifas.** *Boletín de Mercado Libre*
> (mensual, Depósito Legal 2013-10656), y los pliegos tarifarios de distribución
> de gas natural por concesión.

**Desbloquea:** los siete precios de utilidades de `econ_defaults.UTILITY_PRICES`,
que hoy no tienen fuente ninguna, y con ellos el costo de operación de todo el
catálogo. También `rankine`, `nuclear` y `gas_expander`, que esperan un precio de
venta de electricidad para poder recibir un veredicto.

**Qué dato hace falta, del año base de costos (2024):**

- **Electricidad, dos precios y no uno**, porque la que una planta compra y la
  que vende no valen lo mismo. Del boletín: el **precio medio libre**, el de la
  **actividad industrial** que corresponda, y el **precio regulado en barra**. De
  cada uno hay que anotar **qué cubre**: si es solo energía o generación, deja
  fuera potencia, transmisión y peajes, y entonces no es comparable con lo que
  paga una planta. Eso lo dice el propio boletín y hay que copiarlo.
- **Gas natural**, que tampoco es un solo número: **boca de pozo**, **transporte**
  y **distribución**. Del pliego de la concesión que corresponda, los tramos de
  consumo mensual en m³ y el cargo unitario de cada tramo.

**La base en que hacen falta:** costo entregado a la planta, con el capital
dentro. Está explicada en `docs/E9_PRECIOS_DE_UTILIDADES.md`, junto con el único
contraste que se pudo hacer sin fuente externa.

**Por dónde se intentó:** www.osinergmin.gob.pe y www2.osinergmin.gob.pe, los dos
rechazados por la red del entorno de trabajo. Un boletín de 2022 se pudo leer de
una copia guardada del lector de páginas, que sirvió para ubicar la fuente y su
formato, pero no sirve para traer cifras del año base.

---

## 3. Los valores unitarios de importación de la aspirina y sus materias primas

> **U.S. International Trade Commission, DataWeb**, o **UN Comtrade**.

**Desbloquea:** el veredicto del ejemplo `aspirin`. Hacen falta los tres juntos,
porque un ejemplo no queda juzgado solo con el precio del producto.

**Qué consulta hacer**, lista para copiar: importaciones para consumo, **año
2024**, todos los países, **valor CIF** (o de aduana, pero el mismo en las tres),
**cantidad en kg**, y pedir **valor y cantidad**, no solo el cociente. Los tres
códigos, a diez dígitos:

- **2918.22.10 00** — «O-Acetylsalicylic acid (Aspirin)». El producto. La partida
  de seis dígitos es «O-Acetylsalicylic acid, its salts and esters», pero esta
  línea estadística deja las sales y los ésteres aparte, en 2918.22.50 00, así
  que el valor unitario de ésta es de aspirina sola.
- **2918.21.10 00** — «Suitable for medicinal use», bajo «Salicylic acid and its
  salts». La materia prima.
- **2915.24** — «Acetic anhydride». La otra materia prima, partida limpia.

**Ojo con qué es este número:** un valor unitario de importación es un **precio
promedio de comercio**, no una cotización, y mezcla los grados y los orígenes que
se hayan comerciado. Cuando se cargue, hay que decirlo así en la nota del
ejemplo.

**Lo que ya se consiguió:** los tres códigos, confirmados en el *Harmonized
Tariff Schedule* de la USITC, capítulo 29.

**Lo que no:** la acetanilida. El PDF del capítulo se corta en la partida 2918
antes de llegar a la 2924, así que no se pudo confirmar su código. Por química
debería caer en 2924.29, «otros» compuestos con función carboxiamida, que es una
partida genérica cuyo valor unitario no serviría, pero **eso es razonamiento, no
lectura de la nomenclatura**, y por eso no se escribe como hecho.

**Por dónde se intentó:** DataWeb pide cuenta, y comtradeapi.un.org y
www.usitc.gov están rechazados por la red del entorno de trabajo.

---

## 4. El Cp sólido medido de la aspirina

> **Xu, F., Sun, L.-X., Tan, Z.-C., Liang, J.-G., Di, Y.-Y., Tian, Q.-F., y
> Zhang, T. (2004).** «Low-temperature heat capacities and standard molar
> enthalpy of formation of aspirin». *Journal of Thermal Analysis and
> Calorimetry* **76**(2), 481-489.
> DOI `10.1023/B:JTAN.0000028027.37960.8A`

**Desbloquea:** E11.

**Qué dato hace falta:** la **tabla de Cp del sólido** entre 78 y 383 K, o los
coeficientes del ajuste que publica el trabajo.

**Lo que ya se consiguió, del resumen:** ΔfH°(ASA, s) = −(736,41 ± 1,30) kJ/mol y
ΔcH° = −(3945,26 ± 2,63) kJ/mol. **Con eso se cerró E10**, que era lo urgente,
porque el ΔfH° derivado que había estaba 26,2 kJ/mol fuera.

**Qué falta todavía.** El Cp sólido de la aspirina sigue siendo una estimación
por la correlación de Laštovka, que E1 ya avisa que queda del orden de un 10 %
baja. Evaluando el polinomio que cita el resumen salen unos 218 J/(mol·K) a
298,15 K frente a los 189,4 cargados, pero **ese número no se cargó**: es una
cuenta hecha sobre un resumen, no el valor que reporta el trabajo.

**Por dónde se intentó:** la página de Springer vía la redirección de doi.org
devolvió el resumen y nada más. ResearchGate, Semantic Scholar y pubs.acs.org
rechazaron la petición.

---

## 5. La curva de solubilidad de la acetanilida en agua

> **Pawar, R. R., y Kale, S. S.** «Solubility of acetanilide in pure and mixed
> solvents at 288,15 to 313,15 K and its correlation with thermodynamic model».

**Desbloquea:** E14, y con ella el diagrama del laboratorio de la acetanilida.

**Qué dato hace falta:** la tabla de solubilidad en **agua** contra temperatura,
de 288,15 a 313,15 K, con sus unidades.

**Por qué no sirve lo que hay.** Los únicos puntos medidos que se consiguieron
son tres, compilados en Seidell 1919, de tres laboratorios distintos entre 1894 y
1907, y **sus pendientes no concuerdan**: la van't Hoff por tramos da un ΔH de
disolución de +11,05 kJ/mol entre 16 y 25 °C y de +36,85 entre 25 y 30 °C. Con
dos pendientes incompatibles no hay tramo que ajustar. El detalle, con fuentes,
está en `docs/E12_COMPONENTES_ACETANILIDA.md`.

**Lo que sí quedó firme:** el valor a 25 °C, **5,4 g/L**, con tres fuentes
independientes que coinciden (Holleman y Antusch 1894 vía Seidell; HSDB 2000 vía
el expediente de la OCDE; y Rytting 2005 vía Chemeo).

**Por dónde se intentó:** academia.edu, Semantic Scholar y el PDF de la revista
(ijsrset.com, que resultó ser otro trabajo de los mismos autores, sobre
imidazol). Ninguno respondió.

---

## 6. Solubilidad y sublimación de paracetamol, acetanilida y fenacetina

> **Perlovich, G. L., y col.** «Towards an understanding of the molecular
> mechanism of solvation of drug molecules: a thermodynamic approach by crystal
> lattice energy, sublimation, and solubility exemplified by paracetamol,
> acetanilide, and phenacetin». *European Journal of Pharmaceutical Sciences*.
> PMID 16883556.

**Desbloquea:** E14, como alternativa o comprobación del anterior.

**Qué dato hace falta:** la solubilidad acuosa de la acetanilida contra
temperatura, y su entalpía de disolución, que serviría de árbitro entre los dos
tramos incompatibles de Seidell.

**Por dónde se intentó:** ResearchGate lo rechazó. No se probó PubMed Central;
puede que haya copia abierta.

---

## 7. Predicción de solubilidad de derivados de la acetanilida en agua

> **Held, C., Brinkmann, J., Schroder, A.-D., Yagofarov, M. I., y Verevkin,
> S. P. (2018).** «Solubility predictions of acetanilide derivatives in water:
> combining thermochemistry and thermodynamic modeling». *Fluid Phase Equilibria*
> **455**, 43-53. DOI `10.1016/j.fluid.2017.09.023`

**Desbloquea:** E14, de forma indirecta.

**Qué dato hace falta:** no sus predicciones, sino **la bibliografía de datos
medidos que cita** para comparar. El resumen dice que compara con datos de
literatura a 298,15 K, y esa lista es justamente el camino corto a la fuente
primaria.

**Lo que ya se consiguió:** el archivo ThermoML del NIST para ese DOI, que
contiene presión de sublimación de la acetanilida (32 puntos, método de
transpiración) pero **ninguna solubilidad**.

**Por dónde se intentó:** ScienceDirect rechazó la petición.

---

## Notas sobre el entorno

- `archive.org` no acepta descargas directas desde esta sesión (el proxy
  devuelve 403), pero **sí** se puede leer su texto completo con el lector de
  páginas. Así se consiguió Seidell 1919, que es de dominio público.
- PubChem responde con una comprobación de navegador, así que sus fichas no se
  pueden leer. Los mismos datos aparecen en el expediente de la OCDE, que sí
  abre.
- academia.edu, ResearchGate y Semantic Scholar rechazan la petición de forma
  sistemática. No vale la pena volver a intentarlos.
- La red del entorno rechaza además `eia.gov`, `www.usitc.gov`,
  `comtradeapi.un.org` y los dos hosts de `osinergmin.gob.pe`. Para esos no hay
  vuelta que buscar: lo que haga falta de ellos va en esta lista.

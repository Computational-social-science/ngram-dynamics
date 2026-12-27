# Ngram Dynamics · ¿Qué cambió entre *solo* y *sólo* en 2013?

[English](../../README.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **Español** · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.es.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-es-still.svg"><img src="media/lead-es.svg" alt="En 2012 encabeza la comparación ‘sólo’ y en 2013 pasa al primer puesto ‘solo’."></picture></a>

**[Abrir el gráfico en línea ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.es.html)** · **[Abrir el gráfico interactivo local ↗](README.es.html)** · [Datos anuales (CSV)](data/pair-es.csv) · [Laboratorio de lenguas ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=es) · [Clasificaciones ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=es&ui=es)

En la consulta al corpus español (`es`) de Google Books Ngram Viewer archivada el 22 de diciembre de 2026, *solo* adelantó a *sólo* en 2013. Fue el único cambio de orden en 122 pares de años consecutivos comparables entre 1900 y 2022. El Viewer distingue mayúsculas de minúsculas y la consulta usó `smoothing=0`.

<details>
<summary>Ver la figura estática de todos los años</summary>

![Frecuencia anual del Viewer multiplicada por un millón. En el corpus español, la línea continua de ‘solo’ pasa por encima de la discontinua de ‘sólo’ en 2013.](media/pair-es.svg)

</details>

| Año | *solo* | *sólo* |
| --- | ---: | ---: |
| 2012 | 404,10 | 480,20 |
| 2013 | 456,27 | 433,97 |

La tabla y el gráfico usan la fracción anual del Viewer multiplicada por 10⁶. Cada valor tiene como denominador el total de n-gramas de la misma longitud en el corpus y año correspondientes, según el Viewer. Las cifras de la tabla están redondeadas.

[Descargar las dos series en CSV](data/pair-es.csv) · [Consultar la petición, la fecha y las sumas SHA-256](data/sources.json)

## De la grafía al uso

La tilde distingue las dos cadenas que se consultaron. La forma *solo* reúne usos adjetivales y adverbiales, de modo que su frecuencia total no mide qué proporción de los adverbios lleva tilde. Para contestar esa pregunta habría que revisar las ocurrencias en contexto, identificar los usos adverbiales en las dos grafías y contar, entre ellos, cuántos llevan tilde. El cruce de 2013 tampoco permite atribuir el cambio a una recomendación ortográfica. Al preparar las consultas, conserva la tilde y comprueba qué cadena devuelve el Viewer.

## Repetir el cálculo con el archivo descargado

Necesitas Python 3.11 o posterior. En una carpeta vacía, crea un entorno con `python -m venv .venv`. Actívalo con `.\.venv\Scripts\Activate.ps1` en PowerShell o `source .venv/bin/activate` en macOS o Linux. Las órdenes siguientes instalan la distribución 0.2.1 y muestran las versiones del paquete y de sus dos herramientas.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

Una vez instalado el paquete, descarga `pair-es.csv` en el directorio actual y ejecuta `trd pair-es.csv --endpoint 2022 --diagnostics`. Puedes hacer el cálculo sin descargar el repositorio ni volver a consultar el Viewer. El CSV tiene las columnas `group`, `year`, `variant` y `frequency`, con una fila por año y grafía, `es` en `group` y las fracciones originales en `frequency`. En el JSON, `leader_changes` indica un cambio en 122 transiciones comparables.

## Qué ocurre cuando falta un año comparable

Guarda el siguiente bloque como `demo.py` en UTF-8 y ejecútalo con `python demo.py`. Genera `demo-es.csv` con **frecuencias ficticias** y se detiene si el archivo ya existe. Comprueba ahora qué ocurre al introducir un cero y una celda vacía.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("solo", "sólo")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-es.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

El resultado es `1 1`. Hubo un cambio entre 2000 y 2001, la única pareja de años consecutivos que admite un orden estricto en ambos extremos. El cálculo ordinario exige valores positivos y distintos para las dos formas. Un cero devuelto, un dato ausente o un empate impiden ordenar ese año. El cálculo no enlaza años a través de la interrupción.

```sh
trd demo-es.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` y `temporal-rank` son dos nombres del mismo programa. En la versión 0.2.1, `--top-k 1` sigue exigiendo un orden estricto de todas las formas. `--compare-zeros` añade al JSON un cálculo que sitúa un cero devuelto por debajo de un valor positivo y mantiene la celda vacía como desconocida. El denominador del recuento de cambios son los pares de años consecutivos comparables, no el número de años con algún dato.

## Volver a consultar el Viewer

Con conexión, usa una carpeta de salida nueva. La consulta incluye `el` como control positivo. Conserva la petición, el manifiesto y las respuestas originales para poder verificarlos en local. Una respuesta actual puede diferir de la archivada.

```sh
usage-frequency fetch --corpus es --control "el" --term "solo" --term "sólo" --start-year 1900 --end-year 2022 --output books-es
usage-frequency verify books-es
```

Guarda el bloque siguiente como `analizar.py` y ejecútalo con `python analizar.py` desde la carpeta que contiene `books-es`. Verifica la descarga y analiza únicamente las filas de las dos grafías. Con la respuesta archivada imprime `1 122`. El primer número es el recuento de cambios y el segundo, la cobertura de pares de años consecutivos.

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-es")
verify(folder)
with (folder / "annual.csv").open(encoding="utf-8", newline="") as source:
    rows = [
        dict(group=r["corpus"], year=r["year"], variant=r["key"], frequency=r["fraction"])
        for r in csv.DictReader(source) if r["channel"] == "term"
    ]
report = analyze(rows, start_year=1900, endpoint=2022)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

## Documentación y cita

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).

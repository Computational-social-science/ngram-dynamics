# Ngram Dynamics · Frecuencias anuales y cambios de posición

[English](README.en.md) · [简体中文](README.zh-CN.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **Español** · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

¿Cuándo pasó «solo» por delante de «sólo» en los libros en español? Ngram Dynamics compara frecuencias anuales e indica cuándo faltan datos para establecer un orden. También permite analizar archivos CSV sin conexión.

## Instalar desde PyPI

Se necesita Python 3.11 o posterior. En una carpeta vacía, ejecuta `python -m venv .venv`. Activa el entorno con `.\.venv\Scripts\Activate.ps1` en PowerShell o `source .venv/bin/activate` en macOS o Linux.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

La distribución lleva la versión 0.2.1. Cada herramienta tiene su propio número de versión. El análisis básico usa la biblioteca estándar. Para ajustar el modelo de tendencia opcional, ejecuta `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

## Probar cinco años de datos simulados sin conexión

Ejecuta este bloque de Python en la misma carpeta. Crea un CSV en UTF-8 y se detiene si el archivo ya existe. Las **frecuencias son ficticias**. No hace falta descargar el repositorio.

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

El resultado es `1 1`. Solo se pueden comparar dos años consecutivos, 2000 y 2001, y cambia la forma que ocupa el primer puesto. El cero de 2002 y el dato ausente de 2003 interrumpen la serie. En 2004 empieza otro tramo.

## Comprobar los datos en la línea de comandos

```sh
trd demo-es.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` y `temporal-rank` ejecutan la misma herramienta. El informe JSON incluye una segunda comparación que sitúa los ceros observados por debajo de los valores positivos. Las celdas vacías siguen sin tener valor conocido. En esta versión, `--top-k 1` exige que todas las formas se puedan ordenar sin empates.

## Comparar «solo» y «sólo» en libros en español

El comando envía las dos formas y la palabra de control «el» a Google Books. Usa una carpeta de salida nueva. La verificación se realiza localmente. Conserva el manifiesto y las respuestas originales.

```sh
usage-frequency fetch --corpus es --control "el" --term "solo" --term "sólo" --start-year 1900 --end-year 2022 --output books-es
usage-frequency verify books-es
```

### Calcular los cambios a partir de las series verificadas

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

Los datos de diciembre de 2026 dan `1 122`. Entre 1900 y 2022, «sólo» encabeza la lista durante 113 años y «solo» durante los 10 restantes. El cambio se observa en 2013.

## Interpretar el resultado

Cada longitud de n-grama tiene su propio denominador. Mantén constantes el corpus, el intervalo, las mayúsculas y el conjunto de candidatos. Conserva la tilde durante el procesamiento.

«Solo» puede funcionar como adjetivo o adverbio. Para estudiar la tilde en el uso adverbial hay que distinguir ambos usos en contexto. El cruce de frecuencias por sí solo no permite atribuir el cambio a una recomendación ortográfica.

## Documentación y cita

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).

# Ngram Dynamics · Fréquences annuelles et évolution des classements

[English](README.en.md) · [简体中文](README.zh-CN.md) · **Français** · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

À partir de quelle année « clé » devance-t-elle « clef » dans les livres en français ? Ngram Dynamics compare les fréquences annuelles et indique les années où le classement reste indéterminé. Un fichier CSV suffit pour commencer hors ligne.

## Installer le paquet depuis PyPI

Utilisez Python 3.11 ou une version ultérieure. Dans un dossier vide, lancez `python -m venv .venv`. Activez l’environnement avec `.\.venv\Scripts\Activate.ps1` sous PowerShell ou `source .venv/bin/activate` sous macOS ou Linux.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

La distribution porte le numéro 0.2.1. Les deux outils ont leur propre numéro de version. L’analyse courante utilise la bibliothèque standard. Pour le modèle de tendance facultatif, exécutez `python -m pip install "ngram-dynamics[trend]==0.2.1"`.

## Essayer cinq années de données fictives hors ligne

Exécutez ce bloc Python dans le même dossier. Il crée un fichier CSV en UTF-8 sans écraser un fichier existant. Les **fréquences sont fictives**. Le téléchargement du dépôt est inutile.

```python
import csv
from ngram_dynamics import analyze, diagnose

terms = ("clé", "clef")
values = [("0.4", "0.2"), ("0.1", "0.3"), ("0", "0.2"), ("", "0.4"), ("0.3", "0.1")]
rows = [
    dict(group="demo", year=year, variant=term, frequency=value)
    for year, scores in enumerate(values, 2000)
    for term, value in zip(terms, scores, strict=True)
]
with open("demo-fr.csv", "x", encoding="utf-8", newline="") as f:
    out = csv.DictWriter(f, fieldnames=["group", "year", "variant", "frequency"])
    out.writeheader()
    out.writerows(rows)

report = analyze(rows, endpoint=2004, top_k=1)
stats = diagnose(report)["groups"][0]["leader_changes"]
print(stats["changes"], stats["comparable_annual_transitions"])
```

Le résultat attendu est `1 1`. Une seule paire d’années consécutives est comparable, avec un changement en tête entre 2000 et 2001. Le zéro de 2002 et la valeur absente de 2003 interrompent le classement. Une nouvelle série commence en 2004.

## Vérifier le calcul en ligne de commande

```sh
trd demo-fr.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

`trd` et `temporal-rank` lancent le même outil. Le rapport JSON présente séparément le classement où un zéro observé vient après toute valeur positive. Une case vide reste inconnue. Avec `--top-k 1`, la version actuelle exige un ordre strict de toutes les formes avant de retenir la première.

## Comparer « clé » et « clef » dans les livres

La commande envoie les deux graphies et le témoin positif « le » à Google Books. Choisissez un nouveau dossier de sortie. La vérification utilise les fichiers locaux. Conservez le manifeste et les réponses brutes.

```sh
usage-frequency fetch --corpus fr --control "le" --term "clé" --term "clef" --start-year 1900 --end-year 2022 --output books-fr
usage-frequency verify books-fr
```

### Recalculer le classement à partir des deux séries vérifiées

```python
import csv
from pathlib import Path
from ngram_dynamics import analyze, diagnose, verify

folder = Path("books-fr")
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

Le relevé de décembre 2026 donne `1 122`. Sur la période 1900–2022, « clef » arrive en tête pendant 66 ans, puis « clé » pendant 57 ans à partir de 1966. Ce résultat porte sur les deux requêtes en minuscules.

## Interpréter le classement

Les fréquences dépendent de l’ordre du n-gramme. Fixez le corpus, la période, la casse et les graphies en concurrence. La date de passage en tête ne suffit pas à dater une réforme orthographique.

Conservez les accents. La version 0.2.1 accepte « café » avec un é précomposé et refuse la forme décomposée équivalente. Conservez le texte original et documentez toute normalisation NFC. Les apostrophes de « l’amour » exigent un traitement distinct.

## Documentation et citation

[PyPI](https://pypi.org/project/ngram-dynamics/) · [GitHub](https://github.com/Computational-social-science/ngram-dynamics) · [Usage Frequency](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/usage-frequency.md) · [Temporal Rank Dynamics](https://github.com/Computational-social-science/ngram-dynamics/blob/main/docs/temporal-rank.md) · [Google Books](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [MIT](https://github.com/Computational-social-science/ngram-dynamics/blob/main/LICENSE).

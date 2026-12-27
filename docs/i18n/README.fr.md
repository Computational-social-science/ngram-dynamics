# Ngram Dynamics · Que s’est-il passé entre 1965 et 1966 pour *clé* et *clef* ?

[English](../../README.md) · [简体中文](README.zh-CN.md) · **Français** · [Deutsch](README.de.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Русский](README.ru.md) · [עברית](README.he.md)

<a href="https://computational-social-science.github.io/ngram-dynamics/i18n/README.fr.html"><picture><source media="(prefers-reduced-motion: reduce)" srcset="media/lead-fr-still.svg"><img src="media/lead-fr.svg" alt="Entre 1965 et 1966, ‘clé’ passe de la deuxième à la première place, devant ‘clef’."></picture></a>

**[Voir le graphique en ligne ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/README.fr.html)** · **[Ouvrir la page interactive en local ↗](README.fr.html)** · [Données annuelles (CSV)](data/pair-fr.csv) · [Laboratoire des langues ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/lab.html?lang=fr) · [Classements ↗](https://computational-social-science.github.io/ngram-dynamics/i18n/studio.html?lang=fr&ui=fr)

Dans le corpus français de Google Books Ngram Viewer, *clef* arrive en tête en 1965 et *clé* en 1966. Le relevé archivé le 22 décembre 2026 donne un seul changement de tête sur 1900–2022. Il porte sur les deux requêtes en minuscules, avec respect de la casse et sans lissage.

<details>
<summary>Voir la figure statique sur toute la période</summary>

![Parts annuelles par million dans le corpus français, de 1900 à 2022. La courbe continue de ‘clé’ dépasse la courbe en tirets de ‘clef’ en 1966.](media/pair-fr.svg)

</details>

| Année | *clé* | *clef* | Forme en tête |
| --- | ---: | ---: | --- |
| 1965 | 7,365 | 7,972 | *clef* |
| 1966 | 8,466 | 8,144 | *clé* |

Les [requêtes archivées et leurs empreintes](data/sources.json) permettent d’identifier ce relevé. Le tableau présente les fractions du Viewer multipliées par un million, arrondies à trois décimales. Les deux fréquences augmentent entre ces années. Le croisement vient de la hausse plus marquée de *clé*. Pour comprendre ce que recouvrent ces séries, examinez des passages de la même période où la forme désigne, par exemple, un objet qui ouvre une serrure ou un signe de notation musicale. Un changement dans la répartition des contextes pourrait modifier les deux courbes. La date du croisement ne permet pas de dater une réforme orthographique.

## Refaire la lecture à partir du relevé

Créez un environnement dans un dossier vide avec Python 3.11 ou ultérieur et `python -m venv .venv`. Activez-le avec `.\.venv\Scripts\Activate.ps1` dans PowerShell ou `source .venv/bin/activate` sur macOS et Linux. Installez ensuite la version publique utilisée ici.

```sh
python -m pip install "ngram-dynamics==0.2.1"
python -c "import ngram_dynamics as nd; print(nd.__version__)"
usage-frequency --version
trd --version
```

Enregistrez le [relevé annuel français (CSV)](data/pair-fr.csv) sous `pair-fr.csv` dans ce dossier, puis lancez `trd pair-fr.csv --endpoint 2022 --diagnostics`. Une fois le paquet installé et le fichier enregistré, cette vérification se fait hors ligne, sans copie du dépôt. Le tableau contient une ligne par graphie et par année. `group` vaut `fr` et `frequency` conserve la fraction d’origine, avant conversion par million.

Les deux commandes ont leurs propres numéros de version. Les exemples utilisent la distribution 0.2.1 et la bibliothèque standard. Le modèle de tendance est facultatif. Pour l’utiliser, installez `python -m pip install "ngram-dynamics[trend]==0.2.1"`. La version de développement propose des profils de langue et des diagnostics supplémentaires. Elle lit toujours le CSV à quatre colonnes.

### Vérifier ce que le programme compte

Ce test local utilise cinq années fictives. Enregistrez le code dans le même dossier sous `demo-fr.py`, puis lancez `python demo-fr.py`. Il crée un CSV en UTF-8 et s’arrête si le fichier existe déjà.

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

Le résultat `1 1` se lit comme un changement de tête sur une transition annuelle comparable, de 2000 à 2001. Une fraction positive établit un rang seulement si les autres formes sont aussi observées et si leurs valeurs permettent un ordre strict. Une égalité interrompt ce classement. Le zéro renvoyé en 2002 et la valeur manquante en 2003 l’interrompent également, pour deux raisons distinctes.

```sh
trd demo-fr.csv --endpoint 2004 --top-k 1 --diagnostics --compare-zeros
```

L’option `--compare-zeros` donne un résultat JSON distinct en plaçant le zéro renvoyé après toute fraction positive. Un champ vide reste inconnu. `trd` et `temporal-rank` lancent le même outil. Avec `--top-k 1`, la version 0.2.1 affiche la première forme après vérification de l’ordre strict sur l’ensemble des candidates.

## Contrôler la graphie envoyée au Viewer

Conservez l’accent de *clé* et consignez le choix de normalisation. La version 0.2.1 accepte *café* avec un é précomposé et refuse la séquence décomposée équivalente. Si vous convertissez vos chaînes en NFC, gardez aussi les chaînes originales. Les apostrophes, comme celle de *l’amour*, demandent leur propre vérification de segmentation. Pour comparer des fréquences, fixez le corpus, la période et la casse. Le dénominateur annuel dépend de l’ordre du n-gramme.

La commande suivante envoie les deux graphies et le témoin positif `le`. Choisissez un nouveau dossier de sortie. `verify` examine les fichiers locaux. Conservez ensemble le manifeste, les réponses brutes et la table annuelle. Une nouvelle requête peut donner d’autres valeurs après une mise à jour du corpus ou du service.

```sh
usage-frequency fetch --corpus fr --control "le" --term "clé" --term "clef" --start-year 1900 --end-year 2022 --output books-fr
usage-frequency verify books-fr
```

Le script recompte les changements à partir des deux séries vérifiées. L’archive donne `1 122`, soit une inversion en 122 passages d’une année à la suivante. La graphie *clef* devance *clé* de 1900 à 1965 (66 ans), puis *clé* reste en tête de 1966 à 2022 (57 ans). Ce constat dépend des ouvrages retenus et de la façon dont ils ont été indexés.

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

## Sources et citation

[Retour au projet](../../README.md) · [PyPI](https://pypi.org/project/ngram-dynamics/) · [Mesure des fréquences](../usage-frequency.md) · [Analyse des rangs](../temporal-rank.md) · [Google Books Ngram Viewer](https://books.google.com/ngrams/info)

Hu, Z. (2026). *Ngram Dynamics* ([v0.2.1](https://github.com/Computational-social-science/ngram-dynamics/releases/tag/v0.2.1)). [Licence MIT](../../LICENSE).

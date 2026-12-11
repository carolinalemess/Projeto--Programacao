# Netflix Catalog — Projeto de Grupo

Package Python para carregar e analisar o catálogo de filmes e séries da Netflix
(dataset *Netflix Movies and TV Shows*, Kaggle). Só biblioteca standard.

*(Em desenvolvimento.)*

## Utilização

```python
from netflix_catalog import setup_logging, load_catalog
setup_logging("logs/netflix.log")
catalog = load_catalog("data/titles.csv", "data/credits.csv")
print(len(catalog["titles"]), "títulos e", len(catalog["people"]), "pessoas carregados")
```

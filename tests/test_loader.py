"""Testes unitários da leitura dos dados (biblioteca standard ``unittest``).

Usam um mini-dataset criado num diretório temporário, para que os
resultados esperados sejam conhecidos e os testes sejam rápidos.

Executar a partir da pasta do projeto:  python -m unittest -v
"""

import os
import tempfile
import unittest

from netflix_catalog import load_catalog, setup_logging, DataFormatError
from netflix_catalog.loader import parse_list, to_int

TITLES = """id,title,type,description,release_year,age_certification,runtime,genres,production_countries,seasons,imdb_id,imdb_score,imdb_votes,tmdb_popularity,tmdb_score
t1,Alpha,MOVIE,A boxer trains hard for the big fight,2016,R,120,"['action', 'drama']",['US'],,tt1,8.0,20000.0,10.0,7.5
t2,Beta,MOVIE,A boxer fights for glory in the big ring,2018,PG-13,100,"['action', 'drama']",['US'],,tt2,7.0,5000.0,5.0,6.5
t3,Gamma,SHOW,Detectives solve crimes in Lisbon,2020,TV-MA,45,"['crime']","['PT', 'ES']",2.0,tt3,7.6,800.0,3.0,7.0
t4,Delta,MOVIE,A cooking competition,2010,,90,['reality'],[],,,,,1.0,
bad,,MOVIE,linha sem título,2010,,90,[],[],,,,,,
"""

CREDITS = """person_id,id,name,character,role
1,t1,Ana Ator,Hero,ACTOR
1,t2,Ana Ator,Hero 2,ACTOR
1,t3,Ana Ator,,DIRECTOR
2,t1,Rui Realizador,,DIRECTOR
2,t2,Rui Realizador,,DIRECTOR
3,t3,Eva,Detective,ACTOR
3,t3,Eva,Detective,ACTOR
9,t999,Orfao,,ACTOR
"""


class CatalogTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.titles_path = os.path.join(cls.tmp.name, "titles.csv")
        cls.credits_path = os.path.join(cls.tmp.name, "credits.csv")
        with open(cls.titles_path, "w", encoding="utf-8") as f:
            f.write(TITLES)
        with open(cls.credits_path, "w", encoding="utf-8") as f:
            f.write(CREDITS)
        setup_logging(os.path.join(cls.tmp.name, "test.log"), mode="w")
        cls.catalog = load_catalog(cls.titles_path, cls.credits_path)

    @classmethod
    def tearDownClass(cls):
        setup_logging(os.path.join(cls.tmp.name, "other.log"))  # liberta o ficheiro
        cls.tmp.cleanup()


class TestLoader(CatalogTestCase):
    def test_parse_helpers(self):
        self.assertEqual(parse_list("['drama', 'crime']"), ("drama", "crime"))
        self.assertEqual(parse_list("[]"), ())
        self.assertEqual(parse_list("[drama, crime"), ("drama", "crime"))  # mal formatado
        self.assertEqual(to_int("1.0"), 1)
        self.assertIsNone(to_int(""))

    def test_counts_and_types(self):
        stats = self.catalog["stats"]
        self.assertEqual(len(self.catalog["titles"]), 4)
        self.assertEqual(stats["titles"]["skipped"], 1)
        self.assertEqual(stats["credits"]["orphans"], 1)
        self.assertEqual(stats["credits"]["duplicates"], 1)
        t1 = self.catalog["titles"]["t1"]
        self.assertIsInstance(t1["release_year"], int)
        self.assertIsInstance(t1["imdb_score"], float)
        self.assertIsNone(self.catalog["titles"]["t4"]["imdb_score"])

    def test_people_and_credits(self):
        ana = self.catalog["people"]["1"]
        self.assertEqual(ana["roles"], {"ACTOR", "DIRECTOR"})
        self.assertEqual(ana["titles"], {"t1", "t2", "t3"})
        self.assertEqual(len(self.catalog["credits"]["t3"]), 2)  # repetido ignorado
        self.assertNotIn("t999", self.catalog["credits"])        # órfão ignorado

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_catalog("nao/existe.csv", self.credits_path)

    def test_missing_columns(self):
        path = os.path.join(self.tmp.name, "bad.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("id,title\nx,y\n")
        with self.assertRaises(DataFormatError):
            load_catalog(path, self.credits_path)


if __name__ == "__main__":
    unittest.main()

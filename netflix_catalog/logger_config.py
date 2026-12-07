"""Configuração do logging do package.

Todas as mensagens do package são escritas no mesmo ficheiro de log
(por omissão ``logs/netflix.log``) através do logger ``netflix_catalog``.
"""

import logging
import os

LOGGER_NAME = "netflix_catalog"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(module)s.%(funcName)s | %(message)s"


def setup_logging(log_file="logs/netflix.log", level=logging.INFO, mode="a"):
    """Configura o logger do package para escrever num ficheiro.

    Args:
        log_file: caminho do ficheiro de log (a pasta é criada se não existir).
        level: nível mínimo das mensagens a registar.
        mode: "a" para acrescentar ao ficheiro, "w" para o recriar.

    Returns:
        O objeto ``logging.Logger`` configurado.
    """
    folder = os.path.dirname(log_file)
    if folder:
        os.makedirs(folder, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)

    # Evita handlers duplicados se a função for chamada várias vezes
    # (por exemplo, ao reexecutar células de um notebook).
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    file_handler = logging.FileHandler(log_file, mode=mode, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger


def get_logger():
    """Devolve o logger partilhado pelos módulos do package."""
    return logging.getLogger(LOGGER_NAME)

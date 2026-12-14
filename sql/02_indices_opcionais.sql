-- =============================================================
-- OPCIONAL: índices nas chaves estrangeiras
--
-- O PostgreSQL cria índice sozinho para PRIMARY KEY e UNIQUE, mas não
-- para as colunas de chave estrangeira. Nas tabelas associativas a chave
-- primária composta (ex.: Atua (id_ator, id_filme)) só ajuda nas buscas
-- pela primeira coluna. Estes índices aceleram as buscas no sentido
-- contrário (ex.: "elenco de um filme" = Atua filtrada por id_filme).
--
-- A aplicação funciona sem eles; com eles as páginas ficam mais rápidas.
-- Não mudam o modelo relacional. Pode rodar mais de uma vez.
-- =============================================================

CREATE INDEX IF NOT EXISTS idx_filme_id_producao        ON Filme (id_producao);
CREATE INDEX IF NOT EXISTS idx_atua_id_filme            ON Atua (id_filme);
CREATE INDEX IF NOT EXISTS idx_produz_id_estudio        ON Produz (id_estudio);
CREATE INDEX IF NOT EXISTS idx_pertence_id_genero       ON Pertence (id_genero);
CREATE INDEX IF NOT EXISTS idx_faz_parte_id_producao    ON Faz_Parte (id_producao);
CREATE INDEX IF NOT EXISTS idx_pessoa_producao_pessoa   ON Pessoa_Producao (id_pessoa);

ANALYZE;

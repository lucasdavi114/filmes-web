-- =============================================================
-- Só use se aparecer o erro "duplicate key value violates unique
-- constraint ..._pkey" ao cadastrar alguma coisa pela aplicação.
--
-- Isso acontece quando registros foram inseridos informando o ID na mão
-- (como nos INSERTs de teste do relatório, com id 1, 2 e 3): o SERIAL
-- não fica sabendo e tenta usar um número que já existe.
-- Este script ajusta cada sequência para continuar depois do maior ID.
-- =============================================================

SELECT setval(pg_get_serial_sequence('pessoa', 'id_pessoa'),
              COALESCE((SELECT MAX(id_pessoa) FROM Pessoa), 0) + 1, false);

SELECT setval(pg_get_serial_sequence('equipe_producao', 'id_producao'),
              COALESCE((SELECT MAX(id_producao) FROM Equipe_Producao), 0) + 1, false);

SELECT setval(pg_get_serial_sequence('estudio', 'id_estudio'),
              COALESCE((SELECT MAX(id_estudio) FROM Estudio), 0) + 1, false);

SELECT setval(pg_get_serial_sequence('genero', 'id_genero'),
              COALESCE((SELECT MAX(id_genero) FROM Genero), 0) + 1, false);

SELECT setval(pg_get_serial_sequence('ator', 'id_ator'),
              COALESCE((SELECT MAX(id_ator) FROM Ator), 0) + 1, false);

SELECT setval(pg_get_serial_sequence('pessoa_producao', 'id_pessoa_producao'),
              COALESCE((SELECT MAX(id_pessoa_producao) FROM Pessoa_Producao), 0) + 1, false);

SELECT setval(pg_get_serial_sequence('avaliacao', 'id_avaliacao'),
              COALESCE((SELECT MAX(id_avaliacao) FROM Avaliacao), 0) + 1, false);

-- =============================================================
-- Esquema do banco "Filmes" (IMDb) - igual ao capítulo 3.1 do relatório
-- Só é necessário rodar este arquivo se o banco ainda não existir.
-- =============================================================

-- Tabelas independentes
CREATE TABLE Pessoa (
    id_pessoa SERIAL PRIMARY KEY,
    nome VARCHAR(255) NOT NULL,
    nacionalidade VARCHAR(100)
);

CREATE TABLE Equipe_Producao (
    id_producao SERIAL PRIMARY KEY,
    nome_equipe VARCHAR(255) NOT NULL
);

CREATE TABLE Estudio (
    id_estudio SERIAL PRIMARY KEY,
    nome_estudio VARCHAR(255) NOT NULL,
    pais_origem VARCHAR(100)
);

CREATE TABLE Genero (
    id_genero SERIAL PRIMARY KEY,
    nome_genero VARCHAR(100) NOT NULL UNIQUE,
    descricao TEXT
);

-- Tabelas com chaves estrangeiras
CREATE TABLE Ator (
    id_ator SERIAL PRIMARY KEY,
    id_pessoa INT NOT NULL UNIQUE,
    biografia TEXT,
    CONSTRAINT fk_ator_pessoa
        FOREIGN KEY (id_pessoa) REFERENCES Pessoa(id_pessoa)
        ON DELETE CASCADE
);

CREATE TABLE Pessoa_Producao (
    id_pessoa_producao SERIAL PRIMARY KEY,
    id_pessoa INT NOT NULL,
    cargo VARCHAR(100) NOT NULL, -- Ex: 'Director', 'Writer'
    CONSTRAINT fk_pessoaprod_pessoa
        FOREIGN KEY (id_pessoa) REFERENCES Pessoa(id_pessoa)
        ON DELETE CASCADE
);

CREATE TABLE Filme (
    id_filme VARCHAR(20) PRIMARY KEY, -- Formato IMDb (ex: 'tt0073470')
    titulo_filme VARCHAR(255) NOT NULL,
    ano_lancamento INT,
    duracao VARCHAR(30), -- Formato CSV (ex: '1h 38m')
    local_filmagem TEXT,
    sinopse TEXT,
    orcamento NUMERIC(15, 2),
    id_producao INT,
    CONSTRAINT fk_filme_equipe
        FOREIGN KEY (id_producao) REFERENCES Equipe_Producao(id_producao)
        ON DELETE SET NULL
);

CREATE TABLE Avaliacao (
    id_avaliacao SERIAL PRIMARY KEY,
    nota NUMERIC(3, 1), -- Ex: 5.6 (rating_imdb)
    comentario TEXT,
    data_avaliacao DATE,
    id_filme VARCHAR(20) NOT NULL UNIQUE, -- UNIQUE garante o relacionamento 1:1
    CONSTRAINT fk_avaliacao_filme
        FOREIGN KEY (id_filme) REFERENCES Filme(id_filme)
        ON DELETE CASCADE
);

-- Tabelas associativas
CREATE TABLE Faz_Parte (
    id_pessoa_producao INT NOT NULL,
    id_producao INT NOT NULL,
    PRIMARY KEY (id_pessoa_producao, id_producao),
    CONSTRAINT fk_fazparte_pessoaprod
        FOREIGN KEY (id_pessoa_producao) REFERENCES Pessoa_Producao(id_pessoa_producao)
        ON DELETE CASCADE,
    CONSTRAINT fk_fazparte_equipe
        FOREIGN KEY (id_producao) REFERENCES Equipe_Producao(id_producao)
        ON DELETE CASCADE
);

CREATE TABLE Atua (
    id_ator INT NOT NULL,
    id_filme VARCHAR(20) NOT NULL,
    PRIMARY KEY (id_ator, id_filme),
    CONSTRAINT fk_atua_ator
        FOREIGN KEY (id_ator) REFERENCES Ator(id_ator)
        ON DELETE CASCADE,
    CONSTRAINT fk_atua_filme
        FOREIGN KEY (id_filme) REFERENCES Filme(id_filme)
        ON DELETE CASCADE
);

CREATE TABLE Produz (
    id_filme VARCHAR(20) NOT NULL,
    id_estudio INT NOT NULL,
    PRIMARY KEY (id_filme, id_estudio),
    CONSTRAINT fk_produz_filme
        FOREIGN KEY (id_filme) REFERENCES Filme(id_filme)
        ON DELETE CASCADE,
    CONSTRAINT fk_produz_estudio
        FOREIGN KEY (id_estudio) REFERENCES Estudio(id_estudio)
        ON DELETE CASCADE
);

CREATE TABLE Pertence (
    id_filme VARCHAR(20) NOT NULL,
    id_genero INT NOT NULL,
    PRIMARY KEY (id_filme, id_genero),
    CONSTRAINT fk_pertence_filme
        FOREIGN KEY (id_filme) REFERENCES Filme(id_filme)
        ON DELETE CASCADE,
    CONSTRAINT fk_pertence_genero
        FOREIGN KEY (id_genero) REFERENCES Genero(id_genero)
        ON DELETE CASCADE
);

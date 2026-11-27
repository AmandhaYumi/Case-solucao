CREATE TABLE precatorio (
    id              BIGSERIAL PRIMARY KEY,
    numero_processo VARCHAR(25) NOT NULL UNIQUE,
    ente_devedor    TEXT NOT NULL,
    valor_face      NUMERIC(15,2) NOT NULL CHECK (valor_face >= 0),
    apresentado_em  DATE,
    prazo_pagamento DATE,
    CONSTRAINT numero_processo_cnj_chk CHECK (numero_processo ~ '^[0-9]{7}-[0-9]{2}\.[0-9]{4}\.[0-9]\.[0-9]{2}\.[0-9]{4}$')
);

CREATE TABLE importacao_lote (
    id              BIGSERIAL PRIMARY KEY,
    arquivo         TEXT NOT NULL,
    hash_arquivo    TEXT NOT NULL UNIQUE,
    recebido_em     TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          TEXT NOT NULL CHECK (status IN ('processando', 'concluido', 'concluido_com_rejeicoes', 'falhou')),
    total_linhas    INTEGER NOT NULL DEFAULT 0,
    total_aceitas   INTEGER NOT NULL DEFAULT 0,
    total_rejeitadas INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE pagamento (
    id              BIGSERIAL PRIMARY KEY,
    precatorio_id   BIGINT NOT NULL REFERENCES precatorio (id),
    evento_id       TEXT NOT NULL UNIQUE,
    lote_id         BIGINT REFERENCES importacao_lote (id),
    tipo            TEXT NOT NULL CHECK (tipo IN ('pagamento', 'estorno')),
    valor           NUMERIC(15,2) NOT NULL CHECK (valor > 0),
    pago_em         DATE NOT NULL,
    atualizado_em   TIMESTAMPTZ NOT NULL,
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE importacao_rejeitada (
    id              BIGSERIAL PRIMARY KEY,
    lote_id         BIGINT REFERENCES importacao_lote (id),
    arquivo         TEXT NOT NULL,
    registro        INTEGER,
    evento_id       TEXT,
    payload         JSONB NOT NULL,
    motivo          TEXT NOT NULL,
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now()
);

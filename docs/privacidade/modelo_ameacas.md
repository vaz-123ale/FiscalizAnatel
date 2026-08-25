# Modelo de ameaças

Entradas hostis consideradas: HTML/script, fórmula de planilha, CPF/cartão/senha, URL `file://`, localhost, IP privado, dupla submissão e tentativa de alterar o histórico. Controles: Unicode NFKC, limites, remoção/escape de HTML, exportação CSV segura, validação server-side, SSRF denylist, idempotência, limite por sessão e triggers contra update/delete de eventos.

Limites: o protótipo local não possui autenticação pública, WAF, rate limit distribuído ou isolamento de produção; por isso não deve ser publicado.

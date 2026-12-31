# Controle Financeiro

Aplicativo web local para controle financeiro pessoal com Django.

## Índice
- [Controle Financeiro](#controle-financeiro)
  - [Índice](#índice)
  - [Visão Geral](#visão-geral)
  - [Stack e Execução](#stack-e-execução)
  - [Fase 1 - Fundação](#fase-1---fundação)
  - [Fase 2 - Cadastros Fundamentais](#fase-2---cadastros-fundamentais)
  - [Fase 3 - Transações e Transferências](#fase-3---transações-e-transferências)
  - [Fase 4 - Cartões e Faturas](#fase-4---cartões-e-faturas)
  - [Fase 5 - Recorrências e Previsões](#fase-5---recorrências-e-previsões)
  - [Fase 6 - Objetivos e Metas Mensais](#fase-6---objetivos-e-metas-mensais)
  - [Fase 7 - Dashboards e Relatórios](#fase-7---dashboards-e-relatórios)
  - [Fase 8 - Importações XLSX, CSV e OFX](#fase-8---importações-xlsx-csv-e-ofx)
  - [Fase 9 - Insights e Sugestões Automáticas](#fase-9---insights-e-sugestões-automáticas)
  - [Fase 9.1 - Interfaces Operacionais e Parcelamentos](#fase-91---interfaces-operacionais-e-parcelamentos)
  - [Fase 10 - CDI Manual e Estimativas de Rendimento](#fase-10---cdi-manual-e-estimativas-de-rendimento)
  - [Documentação Detalhada](#documentação-detalhada)
  - [Roadmap](#roadmap)

## Visão Geral

O projeto segue como referencia:

- [Escopo do aplicativo](https://lucasdevlop94-1792776715909.atlassian.net/wiki/spaces/FIN/pages/1474561) (Confluence, Histórico › Planos)
- [Plano de Implementação](https://lucasdevlop94-1792776715909.atlassian.net/wiki/spaces/FIN/pages/786454) (Confluence, Histórico › Planos)

## Stack e Execução

- Linguagem: Python
- Framework: Django
- Banco inicial: SQLite
- Ambiente local: Docker Compose
- CI: GitHub Actions

### Desenvolvimento local

Usa `project.settings.dev` (`DEBUG` ligado e chave insegura de desenvolvimento).
Nenhuma variavel de ambiente e necessaria.

```bash
docker compose up --build   # http://localhost:8001
```

```bash
python3 manage.py runserver
python3 manage.py test
```

### Acesso e usuario

Todas as rotas financeiras exigem login (`/login/`); so `/health/` e o login sao publicos.
Nao ha tela de cadastro: crie o usuario uma vez (em dev e em producao) com:

```bash
python3 manage.py createsuperuser
# docker: docker compose run --rm web python manage.py createsuperuser
```

### Dados de exemplo (dev)

Para revisar telas e reproduzir bugs a partir de um estado conhecido, gere 3 meses de
dados coerentes (instituicao, contas, cartao com faturas, categorias, receitas, despesas
pagas e pendentes, compra parcelada, transferencias, recorrencias com previsoes, objetivos,
insights pendentes e um lote de 3 importacoes pendentes para a tela de revisao). Tudo passa pelos services, entao saldos e faturas respeitam as regras.

```bash
python3 manage.py seed_demo_data --reset
# docker: docker compose run --rm web python manage.py seed_demo_data --reset
```

- `--reset` apaga **todos os dados financeiros** do banco antes de gerar (o usuario e preservado). Rodar de novo gera o mesmo resultado.
- Sem `--reset`, o comando so roda com o banco financeiro vazio (inclui importacoes); se ja houver dados, recusa.
- Recusa rodar com `DEBUG=False`, entao nao funciona em producao.

### Deploy (producao)

Para rodar na propria maquina, siga [Producao local com HTTPS](#producao-local-com-https-passo-a-passo).
Esta secao cobre a configuracao geral, com HTTPS terminado por um proxy seu.

Usa `project.settings.prod` (padrao de `wsgi.py` e `asgi.py`), que **falha no
startup** quando a configuracao e insegura: sem `DJANGO_SECRET_KEY`, com chave
curta/padrao, com `DJANGO_DEBUG` verdadeiro ou sem `DJANGO_ALLOWED_HOSTS`.

1. Gere uma chave e defina as variaveis (veja `.env.example`; nunca versione o `.env`):

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

   | Variavel | Obrigatoria | Descricao |
   | --- | --- | --- |
   | `DJANGO_SECRET_KEY` | sim | Chave com 50+ caracteres, nao padrao |
   | `DJANGO_ALLOWED_HOSTS` | sim | Hosts separados por virgula |
   | `DJANGO_DB_PATH` | nao | Padrao `/data/db.sqlite3`, dentro do volume `controle-financeiro-data` |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | nao | Origens HTTPS confiaveis, separadas por virgula |
   | `DJANGO_SECURE_HSTS_SECONDS` | nao | Padrao 3600; suba so depois de validar o HTTPS |
   | `DJANGO_SECURE_PROXY_SSL_HEADER` | nao | `true` se um proxy termina o TLS e envia `X-Forwarded-Proto` |
   | `MAINTENANCE_INTERVAL_SECONDS` | nao | Intervalo da rotina diaria (servico `scheduler`); padrao 3600 |

2. Suba com o compose de producao (gunicorn, estaticos via WhiteNoise, usuario sem privilegios):

   ```bash
   docker compose -f docker-compose.prod.yml up --build -d
   ```

3. Valide a configuracao: `DJANGO_SETTINGS_MODULE=project.settings.prod python manage.py check --deploy --fail-level WARNING`.

Observacoes:

- O banco e SQLite no volume nomeado `controle-financeiro-data` (montado em `/data`): sobrevive a `up --build`, recriacao e `down`/`up`. Usa WAL e espera locks por ate 20 s, com 2 workers.
- **Cuidado:** `docker compose -f docker-compose.prod.yml down -v` apaga o volume, ou seja, o banco e os backups juntos.
- A producao exige HTTPS (cookies seguros e redirect). Atras de um proxy, defina `DJANGO_SECURE_PROXY_SSL_HEADER=true`.
- HSTS comeca em 1 hora; `includeSubDomains`/`preload` (W005/W021) ficam silenciados ate haver um deploy HTTPS validado.
- Se for necessario, o Nginx pode assumir `/static/` no futuro; hoje o WhiteNoise serve os estaticos.

### Producao local com HTTPS (passo a passo)

Para usar o app com dados reais na propria maquina. A producao exige HTTPS, entao o
`docker-compose.local-tls.yml` acrescenta um proxy Caddy com certificado local. O app
responde so em <https://localhost>, e a porta 8000 fica fechada.

Requisitos: Docker Compose 2.24 ou mais novo e as portas 80 e 443 livres. Rode tudo na raiz do projeto.

1. Crie o arquivo de ambiente (o git o ignora; nunca o versione). Se ja existir um
   `.env.prod`, pule este passo:

   ```bash
   cp -n .env.example .env.prod
   ```

   Gere a chave:

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

   No `.env.prod`, preencha estas variaveis e mantenha as demais como estao:

   ```dotenv
   DJANGO_SECRET_KEY=<chave gerada>
   DJANGO_ALLOWED_HOSTS=localhost
   DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost
   DJANGO_SECURE_PROXY_SSL_HEADER=true
   ```

2. Suba o app. As migrations rodam sozinhas:

   ```bash
   docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.local-tls.yml up --build -d
   ```

3. Crie o usuario (so na primeira vez):

   ```bash
   docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.local-tls.yml exec web python manage.py createsuperuser
   ```

4. Abra <https://localhost>. Na primeira visita o navegador avisa sobre o certificado,
   que e gerado pelo Caddy na sua maquina; aceite para continuar.

5. Cadastre a instituicao e a conta antes de importar um extrato.

Use sempre `--env-file .env.prod` e os dois `-f`, inclusive nos comandos de rotina
diaria, backup e restauracao das proximas secoes.

**Dia a dia**

```bash
# ver se esta no ar
docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.local-tls.yml ps
# logs
docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.local-tls.yml logs -f web
# parar, mantendo os dados
docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.local-tls.yml stop
```

**Atualizar para uma versao nova:** faca o backup, atualize a `main` e repita o passo 2.

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.local-tls.yml exec web python manage.py backup_db
```

```bash
git switch main && git pull
```

**Nunca use `down -v`:** ele apaga o volume com o banco e os backups.

| Problema | Causa provavel |
| --- | --- |
| Loop de redirecionamento em `https://localhost` | Faltou `--env-file .env.prod` ou `DJANGO_SECURE_PROXY_SSL_HEADER=true` |
| `http://localhost:8000` redireciona e nao abre | Faltou `-f docker-compose.local-tls.yml`; use `https://localhost` |
| Porta 80 ou 443 em uso | Outro servico da maquina ocupa a porta; pare-o e suba de novo |

### Rotina diaria (previsoes, faturas, metas e insights)

Telas (GET) nunca gravam no banco (ADR-012). O que antes acontecia ao abrir uma tela
passou para o comando `daily_maintenance` (ADR-013), que e idempotente e faz, nesta ordem:

1. gera as previsoes das recorrencias ativas do mes corrente;
2. fecha faturas abertas ou previstas cuja data de fechamento chegou;
3. marca como atrasadas as faturas vencidas sem pagamento total;
4. recalcula `current_amount` e `status` das metas mensais do mes corrente;
5. gera os insights do mes **anterior** (o comando manual `generate_insights` continua usando o mes corrente por padrao).

Cada passo roda em transacao propria: se um falhar, os outros continuam e o comando
termina com erro listando os passos com falha. A saida mostra a contagem por passo.

No compose de producao, o servico `scheduler` (mesma imagem, mesmo volume) espera as
migrations, roda a rotina ao subir e repete a cada `MAINTENANCE_INTERVAL_SECONDS`
(padrao 3600 s). Se a rotina falhar, o servico registra e tenta de novo no proximo ciclo.

```bash
# logs do agendador
docker compose -f docker-compose.prod.yml logs scheduler
# execucao manual
docker compose -f docker-compose.prod.yml exec scheduler python manage.py daily_maintenance
```

Em desenvolvimento nao ha agendador: rode `python manage.py daily_maintenance`
(ou `docker compose run --rm web python manage.py daily_maintenance`) quando quiser
atualizar faturas, metas e previsoes. O backup continua no cron do host (proxima secao).

### Backup e restauracao do banco

O comando `backup_db` usa a API de backup do SQLite (copia consistente com o app rodando) e grava em `/data/backups/db-AAAAMMDD-HHMMSS.sqlite3`, mantendo as 14 copias mais recentes.

```bash
docker compose -f docker-compose.prod.yml exec web python manage.py backup_db
```

Backup diario no host (cron, `crontab -e`; ajuste o caminho do projeto):

```cron
0 3 * * * cd /caminho/controle-financeiro && docker compose -f docker-compose.prod.yml exec -T web python manage.py backup_db
```

Os backups ficam no mesmo volume do banco. Copie-os para fora da maquina de tempos em tempos:

```bash
docker compose -f docker-compose.prod.yml cp web:/data/backups ./backups-copia
```

Restauracao (troque `ARQUIVO` pelo nome da copia):

```bash
docker compose -f docker-compose.prod.yml stop web
docker compose -f docker-compose.prod.yml run --rm --no-deps web sh -c \
  'cp /data/backups/ARQUIVO /data/db.sqlite3 && rm -f /data/db.sqlite3-wal /data/db.sqlite3-shm'
docker compose -f docker-compose.prod.yml start web
```

## Fase 1 - Fundação

Status: concluída

Implementado:

- Projeto Django inicial
- App `core`
- Dockerfile e `docker-compose.yml`
- Workflow de CI inicial
- Health check com teste automatizado

## Fase 2 - Cadastros Fundamentais

Status: concluída

Implementado:

- App `institutions`
- Model `Institution`
- Admin de `Institution`
- Testes de model para `Institution`
- App `categories`
- Model `Category` com hierarquia simples
- Admin de `Category`
- Testes de model para `Category`
- App `accounts`
- Model `FinancialAccount` com vínculo a instituição, tipo, moeda e saldo em `Decimal`
- Admin de `FinancialAccount`
- Testes de model para `FinancialAccount`
- App `cards`
- Model `Card` com regras mínimas para cartões de crédito, benefício, transporte e pré-pago
- Admin de `Card`
- Testes de model para `Card`
- Migrations versionadas para os cadastros fundamentais

## Fase 3 - Transações e Transferências

Status: concluída

Implementado:

- App `transactions`
- Model `Transaction`
- Model `Transfer`
- Admin de `Transaction` e `Transfer`
- Serviços `create_transaction` e `create_transfer`
- Regras para movimentação de saldo por tipo de transação
- Regras para transferências internas entre contas
- Testes de model e serviços para transações e transferências
- Migration versionada para o núcleo de movimentações

## Fase 4 - Cartões e Faturas

Status: concluída

Implementado:

- Model `CardStatement`
- Migration para faturas de cartão
- Vínculo `Transaction.statement`
- Migration para relacionar transações com faturas
- Serviços `get_or_create_card_statement`, `close_statement`, `pay_statement` e `update_statement_status`
- Regras para associar compras no cartão à fatura correta
- Regras para fechamento de fatura sem alteração de saldo
- Regras para pagamento total ou parcial de fatura
- Criação de `statement_payment` ao pagar fatura
- Testes de model e serviços para faturas
- Admin de `CardStatement` no Django Admin

Backlog técnico pós-fase:

- Robustez de concorrência em pagamento de fatura.
- Alinhamento fino entre status de pagamento e impacto em saldo.
- Seletor `get_account_balance` e evoluções de resumo.

Regras importantes:

- Compras no cartão entram na fatura, mas não alteram saldo da conta no momento da compra.
- Fechar a fatura calcula o valor fechado e muda o status, mas não altera saldo.
- Pagar a fatura reduz o saldo da conta de pagamento.
- Pagamento de fatura cria uma transação `statement_payment`, mas essa transação não deve duplicar despesas nos relatórios.

## Fase 5 - Recorrências e Previsões

Status: concluída

Implementado:

- App `recurrences`
- Model `Recurrence`
- Admin de `Recurrence`
- Migration versionada para recorrências
- Serviço `generate_monthly_recurrences_forecasts`
- Serviço `skip_recurrence_for_month`
- Serviço `match_recurrence_with_transaction`
- Serviço `has_relevant_amount_difference`
- Rotas para listar previsões mensais
- Rotas para confirmar, ignorar e ajustar previsões
- Testes de model, serviços e views para recorrências e previsões

Regras importantes:

- Recorrências geram transações previstas (`forecast`), nunca pagas automaticamente.
- Previsões nascem com status `forecasted`.
- Confirmar uma previsão transforma o lançamento em receita ou despesa pendente.
- Ignorar uma previsão marca apenas aquele lançamento como `ignored`.
- Ajustar uma previsão altera o valor previsto e registra a alteração em `notes`.
- Reconciliar uma recorrência com uma transação real registra o vínculo em `notes`.

## Fase 6 - Objetivos e Metas Mensais

Status: concluída

Implementado:

- App `goals`
- Model `Goal`
- Model `MonthlyGoal`
- Admin de `Goal` e `MonthlyGoal`
- Migration versionada para objetivos e metas mensais
- Serviço `calculate_goal_progress`
- Serviço `create_monthly_goal_from_goal`
- Serviço `update_monthly_goal_status`
- Regras para calcular progresso de objetivos de acúmulo
- Regras para calcular progresso de objetivos de redução
- Testes de model e services para objetivos e metas mensais

Regras importantes:

- Objetivos podem ser de acúmulo (`accumulation`) ou redução (`reduction`).
- Objetivos de acúmulo calculam progresso pelo saldo das contas vinculadas.
- Objetivos de redução calculam progresso pelas despesas da categoria no mês.
- Metas mensais podem nascer de um objetivo.
- Metas mensais identificam status `on_track`, `at_risk`, `achieved` e `missed`.
- Transações `forecasted`, `ignored` e `canceled` não entram no cálculo de redução.

## Fase 7 - Dashboards e Relatórios

Status: concluída

Implementado:

- App `reports`
- Selectors para receitas, despesas, gastos por categoria, patrimônio, faturas e metas
- Selector consolidado `get_monthly_dashboard`
- Rota mensal `reports/month/<year>/<month>/`
- View e template do dashboard financeiro mensal
- Testes de selectors e view para relatórios

Regras importantes:

- Transferências internas não entram como receita nem despesa no dashboard.
- Transações `forecasted`, `ignored` e `canceled` ficam fora dos totais principais.
- Pagamentos de fatura não duplicam despesas por categoria.
- Patrimônio considera apenas contas ativas e é agrupado por moeda.

## Fase 8 - Importações XLSX, CSV e OFX

Status: concluída

Implementado:

- App `imports`
- Model `ImportedTransaction`
- Admin de `ImportedTransaction`
- Migration versionada para importações
- Importers `CsvTransactionImporter`, `XlsxTransactionImporter` e `OfxTransactionImporter`
- Dataclass `ImportedTransactionRow` para normalização comum dos formatos
- Service `stage_imported_transactions`
- Service `confirm_imported_transaction`
- Service `discard_imported_transaction`
- Services de hash e detecção de duplicidade
- Selector `get_imported_transactions_for_review`
- Rotas para upload, revisão, confirmação e descarte
- Testes de importers, services, selectors e views

Regras importantes:

- Importações não viram transações reais automaticamente.
- Linhas importadas entram como pendentes para revisão.
- Valores negativos são tratados como despesas sugeridas.
- Valores positivos são tratados como receitas sugeridas.
- CSV, XLSX e OFX são normalizados para o mesmo formato interno.
- OFX usa `FITID` como `external_id` quando disponível.
- Duplicidades podem ser identificadas por `external_id` ou `import_hash`.
- Confirmar uma importação cria uma `Transaction` real usando o fluxo existente de transações.

## Fase 9 - Insights e Sugestões Automáticas

Status: concluída

Implementado:

- App `insights`
- Model `Insight`
- Model `IgnoredPattern`
- Admin de `Insight` e `IgnoredPattern`
- Migrations versionadas para insights e padrões silenciados
- Service `get_category_expense_total`
- Service `suggest_category_limit`
- Service `detect_recurrent_habits`
- Service `approve_insight`
- Service `ignore_insight`
- Service `silence_insight`
- Selectors para insights pendentes, por status, recentes e padrões silenciados
- Rotas para listar, aprovar, ignorar e silenciar insights
- Testes de models, services, selectors e views

Regras importantes:

- Insights nascem como sugestões pendentes.
- Insights não aplicam mudanças automaticamente.
- Aprovar um insight de limite de categoria cria um objetivo de redução e uma meta mensal.
- Ignorar um insight não altera metas, recorrências nem transações.
- Silenciar um insight cria um padrão ignorado para evitar sugestões futuras semelhantes.
- `source_key` evita duplicidade mensal de sugestões.

## Fase 9.1 - Interfaces Operacionais e Parcelamentos

Status: concluída

Implementado:

- Primeiras interfaces HTML para contas, cartões, faturas, categorias e instituições.
- Fluxo próprio de transferências entre contas, separado de `Transaction`.
- App `installments` para domínio de parcelamentos.
- Model `InstallmentPlan`.
- Vínculo de `Transaction` com `installment_plan` e `installment_number`.
- Services para criar, gerar parcelas, cancelar e acompanhar progresso de parcelamentos.
- Selectors para listar parcelamentos ativos, por cartão, detalhe e próximos do fim.
- Templates, forms, views e rotas para parcelamentos.
- Templates, forms, views e rotas para os principais cadastros operacionais.
- Testes de views, selectors, services e regras de domínio para os fluxos criados.

Regras importantes:

- Transferência usa `Transfer` e `create_transfer`, não uma `Transaction` comum.
- Transferências não entram nos totais mensais de receitas ou despesas.
- Pagamento de fatura continua passando por `pay_statement`.
- Parcelamento é uma compra única representada por `InstallmentPlan`.
- Parcelamento gera N transações `card_purchase`, uma para cada parcela.
- Cada parcela é associada à fatura correta do cartão.
- A soma das parcelas fecha exatamente com o valor total.
- A última parcela ajusta diferenças de centavos.
- Cancelar parcelamento não apaga parcelas já geradas.

## Fase 10 - CDI Manual e Estimativas de Rendimento

Status: descontinuado em #196

> O módulo de Rendimentos (app `rates`: CDI manual, configuração de rendimento por conta e simulação) foi descontinuado na issue #196. O código e as tabelas foram removidos; o shell do app foi removido na issue #208. O conteúdo abaixo é mantido apenas como histórico.

Implementado:

- App `rates`
- Model `ReferenceRate` para histórico manual de taxas de referência
- Model `AccountYieldConfig` para configurar rendimento estimado por conta
- CDI anual cadastrado manualmente em decimal financeiro, por exemplo `0.1065`
- Percentual do CDI cadastrado como percentual humano, por exemplo `100.0000`
- Services para salvar taxa, buscar último CDI, simular CDI e estimar rendimento por conta
- Selectors para histórico, últimas taxas, configurações ativas e resumo de rendimento
- Forms, views, urls e templates para CDI, configurações e simulação
- Link `Rendimentos` no menu lateral
- Admin de taxas e configurações de rendimento
- Testes de models, services, selectors e views

Regras importantes:

- Este corte cobre somente CDI manual e estimativas por porcentagem do CDI.
- Dólar, Banco Central, CDI automático, TR, poupança, imposto, IOF e liquidez ficam fora desta etapa.
- A estimativa é educativa, não garantia de rentabilidade.
- Configurações inativas não entram no resumo de rendimento.
- Conta sem configuração ativa não gera estimativa.

## Documentação Detalhada

Os detalhes técnicos das fases 1 a 10 foram migrados para o Confluence, em [Histórico › Fases (1 a 10)](https://lucasdevlop94-1792776715909.atlassian.net/wiki/spaces/FIN/pages/1245185). O contexto vigente (plano-mestre e ADRs) também está no espaço FIN do Confluence; as specs executáveis continuam em `docs/specs/`.

## Roadmap

Os próximos passos seguem o [Plano-mestre: próxima fase (uso real)](https://lucasdevlop94-1792776715909.atlassian.net/wiki/spaces/FIN/pages/950274), no Confluence. O plano de implementação original está em [Plano de Implementação](https://lucasdevlop94-1792776715909.atlassian.net/wiki/spaces/FIN/pages/786454).

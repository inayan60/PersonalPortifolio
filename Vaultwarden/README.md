# Laboratório local · Vaultwarden + Guacamole

[← Portfólio](../README.md)

[Arquitetura](#arquitetura-e-fronteiras) · [Preparar](#preparar-sem-iniciar-serviços) · [Iniciar](#iniciar-apenas-no-laboratório-autorizado) · [LDAP](#ldap-opcional-fora-do-caminho-padrão) · [Recuperação](#validar-parar-e-recuperar) · [Fontes](#fontes-oficiais--consulta-01122026)

Exemplo de estudo para **um host com containers Linux e Docker Compose v2**, não uma instalação de produção. Vaultwarden guarda cofres compatíveis com clientes Bitwarden; Guacamole oferece acesso remoto pelo navegador; Portainer gerencia o Docker e é opcional.

> **Limite de validação:** revisão estática, validação pelo JSON Schema oficial do Compose e conferência dos manuais/imagens em 01/12/2026. Docker não está disponível no ambiente local da revisão. A [CI](https://github.com/inayan60/PersonalPortifolio/actions/workflows/validate.yml) também verifica `docker compose config --quiet`, sem iniciar serviços. Nenhum container, bootstrap SQL em banco real, autenticação, sessão remota, TLS ou restauração foi testado aqui.

## Arquitetura e fronteiras

```text
localhost:8080 ── Vaultwarden ── volume /data (SQLite e anexos)
localhost:8081 ── Guacamole ──── PostgreSQL (rede interna, sem porta publicada)
                        └───── guacd ── destinos remotos autorizados
localhost:9443 ── Portainer ──── socket Docker (perfil management, opcional)
```

- O banco inicializa como `postgres`, com segredo administrativo separado. O script [`initdb/002-create-app.sql`](initdb/002-create-app.sql) cria `guacamole_user` sem superusuário e concede somente conexão, uso de schema/sequências e DML nas tabelas do Guacamole. A senha administrativa não é montada no webapp. Migrações futuras exigem uma rotina administrativa separada.
- `docker-compose.yml` é a fonte canônica; o guia não duplica o YAML.
- Portas web somente em `127.0.0.1`. Banco e `guacd` não publicam portas. `guacd` **não autentica clientes**; nunca exponha 4822. Sua rede precisa de saída para destinos remotos; restrinja essa saída no host/firewall antes de usar.
- Redes separadas evitam comunicação desnecessária com o cofre e a gestão. Isso não equivale a isolamento de produção ou proteção contra o administrador do host.
- O socket Docker permite controle equivalente a root do host. Não inicie Portainer por conveniência em hosts compartilhados. Não há `--tlsskipverify`, HTTP 9000 ou Edge 8000 publicados.
- Compose monta secrets como arquivos locais, **não** oferece a distribuição criptografada do Swarm. Proteja ACL/permissões do host, disco e backups. Não versionar `secrets/`, `.env`, dados ou logs.

### Compose não é Swarm

Este exemplo substitui o modelo anterior de Swarm para tornar o escopo de um único host claro. Use `docker compose`, **não `docker stack deploy`**: perfis, `name` e dependências condicionais deste arquivo não são um contrato com o formato legado v3 de stacks. Swarm exigiria outro projeto: placement de dados persistentes e manager para o socket, secrets externos, rede overlay, readiness e análise de portas no routing mesh. Não inicialize um cluster para seguir este guia.

## Versões escolhidas

| Componente | Versão | Motivo |
| --- | --- | --- |
| Vaultwarden | 1.37.5 | Release estável com correções de segurança, conferida no projeto |
| Guacamole + guacd | 1.6.0 em ambos | Cliente e proxy na mesma versão do manual consultado |
| PostgreSQL | 17.12 | Patch atual da série 17 conferido no docker-library, volume no caminho pré-18; substitui PostgreSQL 13 antigo |
| Portainer CE | 2.45.4 LTS | Release LTS conferida, adesão opcional |

Tags e digests de índice foram conferidos pela API pública do Docker Hub em 01/12/2026 e estão fixados no Compose. Fixação melhora repetibilidade, **não** elimina vulnerabilidades: consulte avisos e atualize tag + digest juntos. Não conecte um volume PostgreSQL 13 a uma imagem 17: migre por dump/restore ou procedimento oficial, em cópia. A versão escolhida não certifica uma matriz integrada testada; confira também requisitos atuais do Portainer para seu Engine.

## Preparar sem iniciar serviços

Pré-requisitos: host dedicado de laboratório, Docker Engine suportado, plugin Compose v2, Bash, OpenSSL e espaço para volumes. Instale pelo [manual Docker da distribuição correta](https://docs.docker.com/engine/install/); não use repositório Ubuntu em Debian nem misture instruções entre distribuições. O grupo `docker` concede privilégios equivalentes a root.

Na pasta `Vaultwarden/`:

```bash
docker version
docker compose version
umask 077
mkdir -p secrets guac-initdb
```

Crie arquivos de segredos **sem newline** e sem imprimir seus conteúdos. Não sobrescreva arquivos de uma instalação existente. Exemplo Bash para um laboratório novo:

```bash
( set -euo pipefail
  set -o noclobber
  openssl rand -hex 32 | tr -d '\n' > secrets/guac_postgres_password
  openssl rand -hex 32 | tr -d '\n' > secrets/guac_postgres_admin_password
  openssl rand -hex 32 | tr -d '\n' > secrets/portainer_admin_password
)
chmod 700 secrets
chmod 600 secrets/*
```

Guacamole 1.6.0 lê o arquivo inteiro, incluindo quebras de linha; por isso não usar `echo` para sua senha. Em Linux, verifique que o usuário do container consegue ler o secret montado: em Compose baseado em arquivo, `uid/gid/mode` não são remapeados como no Swarm. Ajuste propriedade/ACL de forma restrita ao UID/GID necessário, sem tornar segredos legíveis por todos. Em Docker Desktop, confira compartilhamento e ACL do caminho. Não há geração real de credenciais na revisão.

Para Vaultwarden, gere o hash Argon2 do token administrativo pelo comando interativo da imagem fixada (o token deve ser uma senha exclusiva armazenada em gerenciador):

```bash
docker compose run --rm -it --no-deps vaultwarden /vaultwarden hash
```

Esse comando usa o serviço e exige o arquivo `secrets/vw_admin_token` já existente para a montagem; em um laboratório novo, crie-o vazio com `touch secrets/vw_admin_token` e permissões restritas antes. Copie **somente o hash Argon2** gerado para esse arquivo em um editor privado, sem prefixo `ADMIN_TOKEN=` ou aspas. O token original é usado no login; o hash fica no arquivo. Não publique a saída nem o histórico. Como alternativa, use o comando `docker run --rm -it` com a mesma referência de imagem do Compose, sem montar secrets.

`ADMIN_TOKEN_FILE` é suportado pelo Vaultwarden. `ADMIN_TOKEN: /run/secrets/...` configuraria o próprio caminho como token! Não defina as duas variáveis simultaneamente. Alterações feitas no painel podem persistir em `/data/config.json` e sobrepor variáveis; revise a configuração efetiva de forma privada.

### Inicializar o schema Guacamole

Ainda antes de `up`, extraia o SQL da mesma imagem do serviço, sem banco nem infraestrutura externa:

```bash
# Bash: não substitui silenciosamente um SQL já existente.
( set -o noclobber
  docker compose run --rm --no-deps guacamole /opt/guacamole/bin/initdb.sh --postgresql > guac-initdb/001-initdb.sql
)
test -s guac-initdb/001-initdb.sql
# DDL público, sem segredos próprios: precisa ser legível pelo usuário postgres.
chmod 755 guac-initdb
chmod 644 guac-initdb/001-initdb.sql
docker compose --profile management config --quiet
```

A imagem `guacamole/guacamole` aceita o comando de inicialização de schema pelo entrypoint oficial. Caso a imagem/Engine rejeite essa forma, use `docker run --rm` com a referência exata de `image` e `/opt/guacamole/bin/initdb.sh --postgresql`. Nunca prossiga com SQL vazio ou contendo logs de erro. `pg_isready` só confirma disponibilidade do PostgreSQL, não schema ou autenticação. A inicialização automática do Postgres roda **somente com volume vazio**; não reaplica migrações em volume existente. Se falhar parcialmente, diagnostique em cópia, não apague dados para tentar de novo.

O Compose monta primeiro `001-initdb.sql` gerado e depois o script versionado `002-create-app.sql`. O arquivo gerado usa bind com `create_host_path: false`: ausência do SQL deve falhar, não criar um diretório silenciosamente. O segundo script lê a senha de aplicação diretamente do arquivo de secret pelo PostgreSQL administrativo, sem valor de senha no repositório. Ele é exclusivo para instalação nova, não é migração idempotente nem rotina de rotação. Não edite permissões/roles em um banco existente sem plano próprio.

## Iniciar apenas no laboratório autorizado

Os próximos comandos criam containers, redes e volumes locais. Revise o YAML e as permissões antes de executá-los:

```bash
docker compose up -d
docker compose ps
# Opcional, aceitando o risco do socket Docker:
docker compose --profile management up -d portainer
```

| Serviço | URL local | Primeiro acesso |
| --- | --- | --- |
| Vaultwarden | http://localhost:8080 | `/admin` usa o token, não é uma conta de cofre |
| Guacamole | http://localhost:8081/guacamole/ | Schema oficial cria `guacadmin`; troque imediatamente a senha inicial documentada pelo fabricante |
| Portainer | https://localhost:9443 | Senha inicial pelo arquivo; só aplicada ao criar o administrador, não redefine instalação existente |

Vaultwarden mantém cadastros e convites desabilitados. Para criar a primeira conta em um laboratório isolado, habilite temporariamente cadastro (`SIGNUPS_ALLOWED`) em configuração local não versionada, recrie só o serviço e **desabilite imediatamente após criar a conta**, conferindo também `config.json`. Prefira convites com SMTP configurado em uso duradouro. Não há SMTP, MFA, domínio público ou proxy configurados neste exemplo.

Portainer usa certificado autoassinado por padrão. Confira a identidade/fingerprint por um canal confiável; instale certificado confiável para uso duradouro. Versões atuais podem requerer setup token no primeiro acesso: siga o fluxo oficial e consulte logs localmente sem publicá-los. Não desative a verificação TLS como solução.

### TLS e acesso fora da máquina

HTTP em loopback é **somente** para laboratório local; Vaultwarden precisa de contexto seguro para recursos do web vault (`localhost` é exceção dos navegadores). Não troque o bind para `0.0.0.0` para resolver acesso remoto. Para acesso duradouro, planeje proxy HTTPS com certificado válido, firewall/VPN, MFA e backup antes. Ajuste `DOMAIN` ao URL HTTPS real. WebSockets devem ser encaminhados em Vaultwarden e Guacamole; no Guacamole mantenha `/guacamole/`, desabilite buffering do túnel e configure headers/RemoteIpValve apenas para proxies confiáveis. Proxy em outro container não alcança o loopback do host por `localhost`: crie redes específicas e retire publicações desnecessárias, sem conectar todos os serviços indiscriminadamente. TLS no navegador não cifra automaticamente a rede interna ou protocolos RDP/VNC/SSH.

## LDAP: opcional, fora do caminho padrão

O caminho executável usa PostgreSQL local; não tenta conectar a diretório corporativo. Para desenhar uma extensão local privada, consulte o manual 1.6.0 e configure no ambiente do serviço:

```yaml
LDAP_ENABLED: "true"
LDAP_HOSTNAME: ldap.example.invalid
LDAP_PORT: "636"
LDAP_ENCRYPTION_METHOD: ssl
LDAP_USER_BASE_DN: ou=people,dc=example,dc=invalid
LDAP_USERNAME_ATTRIBUTE: uid
LDAP_SEARCH_BIND_DN: cn=guacamole,ou=services,dc=example,dc=invalid
LDAP_SEARCH_BIND_PASSWORD_FILE: /run/secrets/guac_ldap_bind_password
```

É um trecho de **environment**, não um segundo Compose pronto. Adicione a declaração do secret, o arquivo protegido e a concessão em `services.guacamole.secrets`. Use conta de leitura de escopo mínimo e importe a CA no truststore Java por procedimento oficial; nunca desabilite validação de certificado. STARTTLS em 389 também é opção com `LDAP_ENCRYPTION_METHOD: starttls`. Não use simple bind sem TLS. AD normalmente usa `sAMAccountName`, não `uid`; ajuste bases, atributos e filtros ao diretório autorizado.

Com LDAP + banco, nomes correspondentes permitem associar usuários às conexões/permissões do banco; LDAP não cria automaticamente uma autorização apropriada. Defina estratégia para contas locais, provisionamento, grupos e acesso de emergência. Não é necessário mudar schema LDAP se as conexões ficam no banco. O arquivo Java properties não expande `${VAR}`; use variáveis Docker com `_FILE`, suportadas no Guacamole 1.6.0, e `GUACAMOLE_HOME` (não `GUAC_HOME`).

Gravação e redirecionamento de disco ficam desativados: `recording-path` é parâmetro de conexão executado pelo **guacd**, não uma configuração global que basta colocar no properties do webapp. Para adotá-los, planeje armazenamento/permissões do guacd, eventual acesso do webapp para reprodução, proteção de dados pessoais e retenção.

## Validar, parar e recuperar

Após uma execução futura, validar: saúde do DB e tabelas, login local, troca de senha inicial, cadastro fechado, token do cofre, sessão remota apenas para destino de teste autorizado, websocket, portas com bind correto e leitura de secrets pelos usuários dos containers. Não publique logs brutos: podem conter usuários, destinos e tokens.

```bash
docker compose ps
docker compose logs --tail 50 guacamole guacamole-db guacd
# Parar/remover containers e redes sem remover volumes:
docker compose --profile management down
```

**Não use `down -v`, prune ou remoção de volume como rotina.** A preservação de volumes não é um backup. Faça dump consistente do PostgreSQL, cópia consistente do SQLite (API de backup ou serviço parado), anexos/chaves/configuração do Vaultwarden e dados do Portainer. Cifre backups e secrets, guarde fora do host e teste restore isolado. Um `tar` de banco ativo não garante consistência. Antes de atualizar, registre imagens/digests e faça backup; restaurar backup compatível pode ser necessário, pois voltar só a imagem após migração não desfaz schema.

## Fontes oficiais · consulta 01/12/2026

- [Docker Engine: instalação](https://docs.docker.com/engine/install/), [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) e [limites de stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/).
- [Vaultwarden 1.37.5](https://github.com/dani-garcia/vaultwarden/releases/tag/1.37.5), [template de configuração](https://github.com/dani-garcia/vaultwarden/blob/1.37.5/.env.template) e [leitura `_FILE` no código da versão](https://github.com/dani-garcia/vaultwarden/blob/1.37.5/src/util.rs).
- Guacamole 1.6.0: [Docker](https://guacamole.apache.org/doc/1.6.0/gug/guacamole-docker.html), [PostgreSQL](https://guacamole.apache.org/doc/1.6.0/gug/postgresql-auth.html), [LDAP](https://guacamole.apache.org/doc/1.6.0/gug/ldap-auth.html), [implementação `_FILE`](https://github.com/apache/guacamole-client/blob/1.6.0/guacamole/src/main/java/org/apache/guacamole/SystemFileEnvironmentGuacamoleProperties.java).
- [Imagem oficial PostgreSQL](https://hub.docker.com/_/postgres), [política de versões](https://www.postgresql.org/support/versioning/), [roles no PostgreSQL 17](https://www.postgresql.org/docs/17/sql-createrole.html), [GRANT](https://www.postgresql.org/docs/17/sql-grant.html) e [leitura de arquivo pelo superusuário](https://www.postgresql.org/docs/17/functions-admin.html). Esse privilégio de leitura não é concedido ao usuário da aplicação.
- [JSON Schema oficial do Compose](https://github.com/compose-spec/compose-spec/blob/main/schema/compose-spec.json): validação estrutural aprovada nesta revisão, sem substituir `docker compose config` nem execução.
- [Portainer 2.45.4 LTS](https://github.com/portainer/portainer/releases/tag/2.45.4), [instalação](https://docs.portainer.io/start/install-ce/server/docker/linux), [CLI](https://docs.portainer.io/advanced/cli). O site bloqueou a consulta automatizada; instalação e CLI conferidas no [repositório oficial de docs, branch 2.45](https://github.com/portainer/portainer-docs/tree/2.45).
- Tags/digests: API `https://hub.docker.com/v2/repositories/<namespace>/<image>/tags/<version>` para as cinco referências do Compose. Existência no registry não comprova funcionamento conjunto.

# Laboratórios e análise de dados

Estudos de dados públicos e infraestrutura, com código, exemplos e limites de validação explícitos.

## Projetos

| Projeto | O que explorar | Entrega |
| --- | --- | --- |
| [Despesas de Joinville](docs/joinville.md) | Coleta HTTP, normalização de movimentos, análise por função e período | [2025](Gastos_Joinville_2025.ipynb) · [2021–2025](Gastos_Joinville.ipynb) |
| [Laboratório de serviços](Vaultwarden/README.md) | Vaultwarden, Guacamole/PostgreSQL e Portainer opcional em Docker Compose | Configuração local, segredos por arquivo e roteiro de operação |

### O que está demonstrado

- Os notebooks exploram funções, subfunções, natureza e fontes de recursos; 2025 cobre janeiro a agosto, não o ano completo.
- O laboratório separa aplicação web, proxy de protocolos `guacd` e banco. As portas publicadas ficam em loopback; Portainer exige adesão explícita pelo perfil `management`.
- A revisão corrige perda de movimentos por agrupamento, mistura indevida de endpoints e associação de categorias por índice após `explode`. Não há conclusões fiscais certificadas nem implantação validada em produção.

## Reproduzir e verificar

Use Python 3.14 (baseline validado nesta revisão), em um ambiente virtual dedicado:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/validate_repository.py
jupyter lab
```

Os testes executam as células dos notebooks com uma fixture sintética pequena, rede bloqueada e gráficos sem abrir janelas. Não fazem coleta municipal nem iniciam containers. A coleta real exige consentimento explícito na configuração inicial; consulte [períodos, método e limitações](docs/joinville.md) antes de habilitá-la. Para containers, comece pelo [guia do laboratório](Vaultwarden/README.md).

## Licença e dados

Para relatar uma vulnerabilidade sem exposição pública, consulte a [política de segurança](SECURITY.md).

Material de autoria de inayan60 sob [MIT](LICENSE), conforme autorização do autor. Dados públicos, bibliotecas, imagens de containers e outros materiais de terceiros continuam sujeitos às licenças e aos termos das respectivas fontes; não são relicenciados por este repositório.

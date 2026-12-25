# Atalaia

[English](README.md) | **Português**

Plataforma interna de desenvolvimento com SRE assistido por IA, sobre AWS e Kubernetes.

> Em construção. Fase atual: 1, serviços e integração contínua.

## Como começar

Requisitos: `terraform` 1.11 ou mais novo, `pre-commit` e `make`.

```bash
make setup   # instala as verificações de commit
make check   # formatação, segredos e validação
make test    # testa a infraestrutura sem acessar a AWS
```

Para ver um pagamento passar pelos dois serviços de exemplo, com o Docker ligado:

```bash
make services-up     # cerca de 250 MB de memória
make services-test   # aprovação, recusa, repetição, rastro e queda da fila
make services-down
```

Para rodar a plataforma em um Kubernetes local, com o Argo CD instalando tudo a partir do [atalaia-gitops](https://github.com/IsabelaaTeixeira/atalaia-gitops):

```bash
make local        # precisa de cerca de 2 GB de memória livre, além de k3d, kubectl e helm
make local-test   # um pagamento, sincronia com o Git e privilégios recusados
make local-stop   # libera a memória; make local-start retoma
```

Rode `make` para ver todos os comandos.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `terraform/00-base` | Base permanente: estado remoto, acesso do GitHub por OIDC e orçamento |
| `terraform/10-network` | Rede temporária: três zonas, nós privados, um NAT gateway |
| `terraform/20-cluster` | Cluster EKS temporário com Karpenter. Escrito e testado sem acesso à AWS, ainda não aplicado |
| `local` | Ambientes locais: Docker Compose com os dois serviços de exemplo e um cluster Kubernetes |
| `tests` | Testes de ponta a ponta |
| `charts/service` | Helm chart usado por todos os serviços. Veja os [exemplos](charts/service/examples) |
| `docs/decisions` | Registros de decisão de arquitetura, em inglês |

O estado desejado dos clusters fica em um repositório separado, `atalaia-gitops`.

## Criar a base na AWS

Esta etapa pertence à fase 3. Nada antes dela precisa de conta na AWS. Exige uma conta própria e login com credenciais temporárias.

1. Copie `terraform/00-base/terraform.tfvars.example` para `terraform.tfvars` e preencha. O arquivo é ignorado pelo Git.
2. Rode `make base-plan`, leia o resultado e depois rode `make base-apply`.
3. Copie `backend.tf.example` para `backend.tf`, com o nome do bucket exibido, e rode `terraform init -migrate-state` na mesma pasta.
4. No GitHub, crie as variáveis `AWS_PLAN_ROLE` e `MONTHLY_LIMIT_USD` e o segredo `ALERT_EMAIL`.

# Atalaia

[English](README.md) | **Português**

Plataforma interna de desenvolvimento com SRE assistido por IA, sobre AWS e Kubernetes.

> Em construção. Fase atual: 4, observabilidade, rodando localmente. Nada roda na AWS ainda.

## Como a IA ajuda

> Planejado para a fase 9. Os alertas, rastros e runbooks que ela vai ler já existem.

Um agente de IA investiga problemas que chegam por dois caminhos. Uma pessoa aprova tudo o que ele propõe.

- **Um alerta dispara.** O agente lê métricas, logs e rastros, escreve a causa provável com links para as evidências e propõe a correção em um pull request.
- **Um cliente abre um ticket.** Muitos problemas não disparam alerta. O agente separa falha técnica de dúvida, compara a reclamação com a telemetria e preenche sozinho o relatório do problema.

O fluxo de tickets tem duas verificações humanas separadas:

```mermaid
flowchart LR
  ticket[Ticket do cliente] --> triagem[IA separa e agrupa]
  triagem --> relatorio[IA preenche o relatório]
  relatorio --> primeira{"Dev: é esse<br>o problema?"}
  primeira -->|não| relatorio
  primeira -->|sim| correcao[IA abre pull request com teste]
  correcao --> segunda{"Dev: essa é<br>a solução?"}
  segunda -->|sim| entrega[Caminho normal de entrega]
```

Com uma só verificação, uma correção bem escrita para o problema errado poderia passar. O agente pode ler, mas não tem permissão para alterar o cluster, ler segredos nem aprovar os próprios pull requests.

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

Para ver métricas, rastros, logs, alertas e o painel, que usam cerca de 700 MB de memória no total:

```bash
make monitoring-up     # painel em http://localhost:3000
make monitoring-test   # derruba o banco e segue a falha do alerta até o rastro e os logs
make monitoring-down
```

Para rodar a plataforma em um Kubernetes local, com o Argo CD instalando tudo a partir do [atalaia-gitops](https://github.com/IsabelaaTeixeira/atalaia-gitops):

```bash
make local        # precisa de 2,5 GB de memória livre, além de k3d, kubectl e helm
make local-test   # um pagamento, sincronia com o Git, políticas e regras de rede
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
| `observability` | Objetivos, alertas com seus testes e o painel. Veja os [runbooks](docs/runbooks) |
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

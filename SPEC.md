# Especificação — IPED WebAPI Launcher

Versão da especificação: 1.0
Escrita conforme SDD (Specification-Driven Development). Cada requisito tem um
ID. Os testes automatizados citam esses IDs.

## 1. Objetivo

Dar ao usuário uma interface gráfica para iniciar o `iped-webapi.jar` sem usar
a linha de comando.

O jar recebe três parâmetros (fonte: `iped/engine/webapi/Main.java`):

| Parâmetro   | Padrão    | Descrição                                        |
|-------------|-----------|--------------------------------------------------|
| `--sources=`| (obrigatório) | Arquivo JSON `[{"id": "...", "path": "..."}]` |
| `--host=`   | `0.0.0.0` | IP de escuta do servidor                         |
| `--port=`   | `8080`    | Porta do servidor                                |

## 2. Requisitos funcionais

### Casos (CAS)
- **CAS-01** O usuário seleciona uma pasta e aperta "Adicionar". Ele pode
  repetir para adicionar mais pastas.
- **CAS-02** A ferramenta sugere o nome (id) do caso a partir do nome da pasta.
  O id contém só `a-z`, `0-9`, `-` e `_`. Acentos são removidos.
- **CAS-03** Um id é único. Se o id já existe, a ferramenta adiciona o sufixo
  `-2`, `-3`, etc.
- **CAS-04** O usuário pode editar o id. Id vazio, inválido ou duplicado é
  rejeitado.
- **CAS-05** Uma pasta de caso válida contém `iped/index`, `iped/lib` e
  `iped/data` (mesma regra de `IPEDSource.checkIfIsCaseFolder`).
- **CAS-06** Se a pasta selecionada não é um caso, mas contém casos em
  subpastas (até 3 níveis), a ferramenta pergunta antes de mostrar os casos
  na lista: "Adicionar todos", "Escolher quais" ou "Cancelar". Em "Escolher
  quais", a ferramenta mostra uma lista de seleção com nome, pasta e versão.
  Casos que já estão na lista aparecem desabilitados.
- **CAS-07** A mesma pasta não é adicionada duas vezes.
- **CAS-08** O usuário pode remover casos da lista.
- **CAS-09** Os casos são salvos e carregados na próxima execução.

### Localização do jar (JAR)
- **JAR-01** A ferramenta procura `iped-webapi.jar` primeiro em `C:\iped`
  (até 4 níveis).
- **JAR-02** Se não encontra, a ferramenta varre os discos locais em segundo
  plano. O usuário pode cancelar a varredura.
- **JAR-03** O usuário pode marcar "Informar caminho manualmente" e escolher o
  arquivo.
- **JAR-04** O caminho escolhido é salvo.
- **JAR-05** A pasta raiz do IPED é a pasta pai de `lib` (layout de release:
  `<IPED>\lib\iped-webapi.jar`).

### Rede (NET)
- **NET-01** Modo automático: host `0.0.0.0`, porta `8080`.
- **NET-02** Modo manual: o usuário informa IP e porta.
- **NET-03** IP válido: IPv4, `localhost` ou nome de host. Porta: 1–65535.
- **NET-04** Para acessar a API, a ferramenta usa `127.0.0.1` quando o host é
  `0.0.0.0`.
- **NET-05** O usuário pode salvar a configuração do servidor (IP e porta)
  com um nome, aplicar uma configuração salva e excluí-la.

### Versões do IPED / Lucene (VER)
- **VER-01** O IPED copia `lib` e `jre` para dentro de cada caso
  (`Manager.java`). A ferramenta lê a versão do IPED no `MANIFEST.MF`
  (`Class-Path`) do `iped-webapi.jar` do caso e a versão do Lucene no arquivo
  `iped/index/segments_N`.
- **VER-02** Se um caso não é compatível com o jar escolhido (versão do IPED
  diferente ou Lucene de outra versão principal), a verificação prévia
  informa o problema (PRE-09) e oferece "Iniciar um servidor por versão".
- **VER-03** No modo "um servidor por versão", os casos compatíveis usam o jar
  escolhido. Os outros são agrupados por versão. Cada grupo usa o jar e o JRE
  do próprio caso e a porta seguinte (8080, 8081, ...).

### Ajuda por IA (IA)
- **IA-01** O botão "Copiar pergunta para IA" copia um texto pronto com:
  instrução para responder com a solução exata e sem rodeios, sistema
  operacional, Java, jar, comando executado, casos e versões, problemas
  detectados e as últimas 80 linhas do log.

### Java (JAVA)
- **JAVA-01** Ordem de procura: JRE do IPED (`<IPED>\jre\bin\java.exe`),
  `JAVA_HOME`, `PATH`, pastas de instalação conhecidas.
- **JAVA-02** A versão mínima é 11. A versão é lida de `java -version`.
- **JAVA-03** Entre candidatos válidos, a ordem de preferência é: JRE do IPED,
  depois versão 11, depois a maior versão.

### Execução (RUN)
- **RUN-01** O botão "Iniciar servidor" executa as verificações prévias
  (seção 3). Se existe erro, o servidor não inicia.
- **RUN-02** A ferramenta grava o arquivo `sources.json` e executa:
  `java -Dfile.encoding=UTF-8 [-Xmx] -jar iped-webapi.jar --sources=... --host=... --port=...`
  com a pasta de trabalho na raiz do IPED. Sem janela de console.
- **RUN-03** O log do processo aparece ao vivo.
- **RUN-04** O botão "Parar servidor" encerra o processo.
- **RUN-05** Ao fechar a ferramenta, o servidor é encerrado.
- **RUN-06** Após iniciar, a ferramenta testa `GET /sources` até responder ou
  até o tempo limite (90 s). O resultado aparece na tela (teste de saúde).
- **RUN-07** O botão "Abrir no navegador" abre `http://<host>:<porta>/sources`.
- **RUN-08** O usuário pode repetir o teste de saúde a qualquer momento.

### Requisições no log (REQ)
- **REQ-01** Com a opção "Mostrar requisições no log" (padrão: ligada), a
  ferramenta abre a porta escolhida e repassa cada requisição ao jar, que
  escuta em 127.0.0.1 numa porta interna livre.
- **REQ-02** Cada requisição gera uma linha no log: hora, método, caminho com
  a consulta, status, tempo, tamanho e IP do cliente.
- **REQ-03** O proxy repassa todos os métodos HTTP, o corpo e os cabeçalhos
  (menos os hop-by-hop) e transmite a resposta em partes, sem carregar o arquivo
  inteiro na memória. Se o jar não responde, o cliente recebe 502.

### Organização em abas (ABA)
- **ABA-01** A janela tem 2 abas: "Servidor IPED" (casos, IPED, rede e
  servidor) e "Log e diagnóstico".
- **ABA-02** A aba "Log e diagnóstico" tem o log único, com filtros (Servidor
  IPED e Requisições HTTP), e os problemas com "Corrigir", "Copiar pergunta
  para IA" e "Tentar iniciar de novo". Quando o servidor falha, a ferramenta
  abre esta aba, e o título dela mostra o número de problemas.
- **ABA-03** O cabeçalho mostra o estado do servidor, o botão de tema e o
  botão de administrador.
- **ABA-04** O MCP não faz parte desta ferramenta (decisão de 2026-11-15): ele
  terá uma interface própria (router-mcp).

### Diagnóstico e correção (FIX)
- **FIX-01** A ferramenta analisa o log e identifica os erros da seção 4.
- **FIX-02** Para cada erro, a ferramenta mostra causa e solução em português.
- **FIX-03** Quando existe correção automática, a ferramenta oferece o botão
  "Corrigir".
- **FIX-04** Java ausente ou antigo: a ferramenta pede permissão e executa
  `winget install --id EclipseAdoptium.Temurin.11.JDK --exact` com
  privilégio de administrador (UAC). Depois procura o Java de novo.
- **FIX-05** Se o winget não existe, a ferramenta informa e abre a página de
  download do Temurin 11.
- **FIX-06** O usuário pode reiniciar a ferramenta como administrador.

## 3. Verificações prévias (PRE)

| ID     | Verificação                        | Gravidade |
|--------|------------------------------------|-----------|
| PRE-01 | Existe pelo menos um caso          | erro      |
| PRE-02 | Cada caso existe e é válido (CAS-05)| erro     |
| PRE-03 | Ids válidos e únicos               | erro      |
| PRE-04 | Jar existe                         | erro      |
| PRE-05 | Java encontrado                    | erro (correção: winget) |
| PRE-06 | Java ≥ 11                          | erro (correção: winget) |
| PRE-07 | Host e porta válidos               | erro      |
| PRE-08 | Porta livre                        | erro (correção: próxima porta livre) |
| PRE-09 | Casos de outra versão do IPED/Lucene | erro (correção: um servidor por versão) |
| PRE-10 | Grupo de versão sem jar próprio no caso | erro (manual) |

## 4. Erros conhecidos em tempo de execução (ERR)

| ID     | Padrão no log                                  | Causa | Correção |
|--------|------------------------------------------------|-------|----------|
| ERR-01 | `UnsupportedClassVersionError`, `compiled by a more recent version` | Java antigo | winget |
| ERR-02 | `Unable to access jarfile`                     | Jar não encontrado | escolher jar |
| ERR-03 | `BindException`, `Address already in use`      | Porta ocupada | outra porta |
| ERR-04 | `Cannot assign requested address`              | IP não pertence à máquina | usar 0.0.0.0 |
| ERR-05 | `Index not found`                              | Pasta do caso sem índice | remover caso |
| ERR-06 | `duplicated id`                                | Id repetido | renomear |
| ERR-07 | `Image not found`, `ImageNotFound`             | Imagem de evidência movida | manual |
| ERR-08 | `OutOfMemoryError`                             | Memória insuficiente | aumentar `-Xmx` |
| ERR-09 | `IndexFormatTooNew/OldException`               | Caso de outra versão do IPED | usar IPED da versão do caso |
| ERR-10 | `LockObtainFailedException`, `database is locked` | Caso aberto em outro programa | fechar o outro programa |
| ERR-11 | `ParseException`                               | sources.json inválido | regravar |
| ERR-12 | `NoClassDefFoundError`, `ClassNotFoundException` | Jar fora da pasta `lib` do IPED | escolher o jar original |
| ERR-13 | `AccessDeniedException`, `Access is denied`    | Sem permissão na pasta | executar como administrador |
| ERR-14 | Processo termina sem padrão conhecido          | Desconhecida | pergunta para IA |
| ERR-15 | `CorruptIndexException`                        | Índice corrompido | copiar o caso de novo |
| ERR-16 | `Invalid maximum heap size`, `Could not reserve enough space` | -Xmx inválido | memória padrão |
| ERR-17 | `UnsatisfiedLinkError`                         | DLL nativa não carregou | manual / IA |

Sucesso: a linha `Jersey app started` aparece e `GET /sources` responde 200.

## 5. Requisitos não funcionais (NFR)
- **NFR-01** Nenhum arquivo de código tem mais que 1000 linhas.
- **NFR-02** Complexidade ciclomática por função ≤ 10 (medida com radon).
- **NFR-03** Comentários de código em inglês. Texto da interface em português.
- **NFR-04** Camadas separadas: `domain` (regras puras), `services` (sistema
  operacional, arquivos, processos), `ui` (PySide6).
- **NFR-05** A interface não trava: varredura, teste de saúde e winget
  executam em segundo plano.
- **NFR-06** Configuração em `%APPDATA%\IpedWebApiLauncher\config.json`.
- **NFR-08** A interface tem modo escuro e modo claro. O botão no cabeçalho
  alterna o modo, e a escolha é salva (`theme` em config.json). Nos dois modos,
  o contraste do texto é de pelo menos 4,5:1 (teste automático).
- **NFR-07** Entrega: um `.exe` portátil (PyInstaller, `--onefile`).

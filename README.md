# IPED WebAPI Launcher

Interface gráfica para iniciar o `iped-webapi.jar` do [IPED](https://github.com/sepinf-inc/IPED) sem usar a linha de comando.

Você escolhe as pastas dos casos e clica em **Iniciar servidor**. A ferramenta localiza o IPED e o Java, verifica a configuração, inicia a API e mostra o log ao vivo. Quando ocorre um erro, a ferramenta explica a causa e oferece a correção.

![Janela principal](docs/screenshots/escuro/01_janela_principal.png)

## Índice

- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Como usar](#como-usar)
- [Opções avançadas](#opções-avançadas)
- [Diagnóstico e correções automáticas](#diagnóstico-e-correções-automáticas)
- [Segurança da rede](#segurança-da-rede)
- [Configuração salva](#configuração-salva)
- [Perguntas frequentes](#perguntas-frequentes)
- [Gerar o .exe](#gerar-o-exe)
- [Desenvolvimento](#desenvolvimento)
- [Licença](#licença)

## Requisitos

| Item | Requisito |
|---|---|
| Sistema | Windows 10 ou Windows 11 |
| IPED | Uma instalação do IPED que contém `lib\iped-webapi.jar` |
| Casos | Pelo menos um caso já processado pelo IPED |
| Java | Versão 11 ou superior. A ferramenta usa o JRE do IPED quando ele existe. Se não existe Java, a ferramenta oferece a instalação. |

Um caso válido é uma pasta que contém a subpasta `iped` com as pastas `index`, `lib` e `data`.

## Instalação

A ferramenta é um arquivo `.exe` portátil. Não existe instalador.

1. Abra a página [Releases](../../releases) deste repositório.
2. Baixe o arquivo `IPED-WebAPI-Launcher.exe`.
3. Copie o arquivo para uma pasta do seu computador.
4. Dê dois cliques no arquivo.

O Windows pode mostrar o aviso "O Windows protegeu o computador", porque o arquivo não tem assinatura digital. Clique em **Mais informações** e depois em **Executar assim mesmo**.

Se a página Releases não tem o arquivo, gere o `.exe` conforme a seção [Gerar o .exe](#gerar-o-exe).

## Como usar

A janela tem 2 abas: **Servidor IPED** e **Log e diagnóstico**. Faça os passos 1 a 4 na aba **Servidor IPED**.

### Passo 1: adicionar os casos

1. Clique em **+ Adicionar pasta**.
2. Selecione a pasta de um caso.
3. Repita para cada caso.

A ferramenta sugere o nome (id) do caso a partir do nome da pasta. Dê dois cliques no nome para editar. O nome aceita letras minúsculas sem acento, números, `.`, `-` e `_`.

Se a pasta selecionada contém vários casos em subpastas (até 3 níveis), a ferramenta pergunta: **Adicionar todos**, **Escolher quais** ou **Cancelar**.

Para tirar um caso da lista, clique em **Remover**. A pasta do caso não é apagada.

### Passo 2: localizar o IPED

Deixe a opção **Localizar automaticamente** marcada. A ferramenta procura o `iped-webapi.jar` em `C:\iped`. Se não encontra, a ferramenta varre todos os discos locais. Você pode cancelar a varredura.

Para indicar o arquivo, marque **Informar o caminho manualmente** e selecione `<pasta do IPED>\lib\iped-webapi.jar`.

A ferramenta mostra a versão do jar (IPED e Lucene) e o Java que ela vai usar.

### Passo 3: definir a rede

| Opção | Resultado |
|---|---|
| **Automático** | IP `0.0.0.0`, porta `8080`. A API aceita conexões de qualquer computador da rede. |
| **Definir IP e porta** | Você digita o IP e a porta. Use `127.0.0.1` para aceitar conexões somente desta máquina. |

Para guardar um IP e uma porta com um nome, clique em **Salvar**. Para aplicar uma configuração guardada, selecione o nome na lista **Configurações salvas**.

### Passo 4: iniciar o servidor

1. Clique em **Iniciar servidor**.
2. Aguarde o indicador **Servidor em execução** no cabeçalho.
3. Leia o endereço no quadro **Endereço da API**.

Antes de iniciar, a ferramenta verifica os casos, os nomes, o jar, o Java, o IP, a porta e as versões. Se existe um erro, o servidor não inicia e a aba **Log e diagnóstico** mostra o problema.

Depois de iniciar, a ferramenta testa `GET /sources` até a API responder (limite de 90 segundos). O resultado aparece no quadro **Teste de saúde**.

![Servidores em execução](docs/screenshots/escuro/06_servidores_em_execucao.png)

### Usar a API

- **Abrir no navegador** abre `http://<IP>:<porta>/sources`. Essa página lista os casos carregados.
- **Testar saúde** repete o teste da API.
- Um clique no indicador **Servidor em execução** copia o endereço.

Outros programas (por exemplo um agente de IA ou um script) usam o mesmo endereço para pesquisar nos casos.

### Parar o servidor

Clique em **Parar servidor**. Quando você fecha a janela, a ferramenta também para o servidor.

## Opções avançadas

As opções ficam no quadro **Rede do servidor**, na parte **Avançado**.

| Opção | Função |
|---|---|
| **Um servidor por versão do IPED** | Use quando os casos são de versões diferentes do IPED ou do Lucene. A ferramenta inicia um servidor para cada versão, em portas seguidas (8080, 8081, ...). Cada servidor usa o jar e o JRE do próprio caso. |
| **Mostrar requisições no log** | A ferramenta recebe cada requisição, grava uma linha no log e repassa a requisição ao `iped-webapi.jar`. A linha mostra hora, método, caminho, status, tempo, tamanho e IP do cliente. A opção vale a partir do próximo início do servidor. |
| **Memória máxima do Java (MB)** | Define o `-Xmx`. Campo vazio: o Java escolhe. Exemplo: `8192` para 8 GB. |

O botão de tema no cabeçalho alterna entre o modo escuro e o modo claro.

![Requisições no log](docs/screenshots/escuro/09_requisicoes_no_log.png)

## Diagnóstico e correções automáticas

Quando o servidor falha, a ferramenta abre a aba **Log e diagnóstico**. Para cada problema, a aba mostra a causa e a solução. O botão **Corrigir** aparece quando existe uma correção automática.

| Problema | Correção |
|---|---|
| Java ausente ou anterior ao 11 | Executa `winget install --id EclipseAdoptium.Temurin.11.JDK --exact` com permissão de administrador (UAC) |
| Computador sem winget | Abre a página de download do Temurin 11 |
| Porta ocupada | Usa a próxima porta livre |
| IP que não pertence à máquina | Usa `0.0.0.0` |
| Caso sem índice ou pasta inexistente | Remove o caso da lista |
| Nome de caso repetido ou inválido | Renomeia o caso |
| Casos de outra versão do IPED/Lucene | Inicia um servidor por versão |
| Falta de memória (`OutOfMemoryError`) | Aumenta o `-Xmx` (até 75% da RAM) |
| `-Xmx` inválido | Volta para a memória automática |
| Acesso negado | Reinicia a ferramenta como administrador |
| Jar fora da pasta `lib` ou jar não encontrado | Você escolhe o jar ou varre os discos |

Estes problemas não têm correção automática: imagem de evidência movida, caso aberto em outro programa, índice corrompido e DLL nativa que não carrega. A ferramenta mostra a causa e a ação manual.

A lista completa de verificações e erros está em [SPEC.md](SPEC.md), seções 3 e 4.

### Pedir ajuda a uma IA

O botão **Copiar pergunta para IA** copia um texto completo para a área de transferência. Cole o texto no ChatGPT, Claude, Gemini ou outra IA.

O texto contém o sistema operacional, o Java, o jar, o comando executado, os nomes e as pastas dos casos, os problemas detectados e as últimas 80 linhas do log. Leia o texto antes de enviar: os nomes e as pastas dos casos podem ser informação sigilosa. Um exemplo está em [exemplo_pergunta_para_IA.txt](docs/screenshots/escuro/exemplo_pergunta_para_IA.txt).

## Segurança da rede

- Esta ferramenta não adiciona autenticação nem criptografia à API.
- Com o IP `0.0.0.0`, qualquer computador que alcança esta máquina pela rede pode consultar os casos.
- Para uso somente local, selecione **Definir IP e porta** e use `127.0.0.1`.
- Para uso em rede, limite o acesso à porta com o firewall do Windows.

## Configuração salva

A ferramenta grava a configuração em:

```
%APPDATA%\IpedWebApiLauncher\config.json
```

O arquivo guarda os casos, o caminho do jar, a rede, as configurações de rede com nome, a memória, o tema e as opções avançadas. Para voltar ao estado inicial, feche a ferramenta e apague esse arquivo.

## Perguntas frequentes

**A ferramenta instala o IPED?**
Não. Instale o IPED e processe os casos antes.

**A ferramenta altera os casos?**
Não. A ferramenta só lê as pastas dos casos para identificar a versão.

**Preciso executar como administrador?**
Normalmente não. Use o botão **Reiniciar como administrador** quando o Windows nega o acesso a uma pasta.

**O servidor não inicia e a causa é desconhecida. O que eu faço?**
Abra a aba **Log e diagnóstico**, clique em **Copiar pergunta para IA** e cole o texto em uma IA.

**Onde fica a interface para MCP?**
O MCP não faz parte desta ferramenta.

## Gerar o .exe

### Opção 1: Windows local

1. Instale o Python 3.10 ou superior de [python.org](https://www.python.org/downloads/). Marque **Add python.exe to PATH**.
2. Instale um JDK 11 ou superior. Os testes de ponta a ponta precisam do JDK.
3. Baixe o código:

```bat
git clone https://github.com/urlan/iped-webapi-launcher.git
cd iped-webapi-launcher
```

4. Execute:

```bat
build.bat
```

O script cria um ambiente virtual, instala as dependências, executa os testes e gera `dist\IPED-WebAPI-Launcher.exe`.

### Opção 2: GitHub Actions

O workflow [build.yml](.github/workflows/build.yml) executa os testes no Windows a cada envio e publica o `.exe` como artefato. Abra a aba **Actions**, selecione a execução mais recente e baixe o artefato `IPED-WebAPI-Launcher`.

## Desenvolvimento

Executar a partir do código-fonte:

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python run.py
```

Executar os testes no PowerShell:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -q
```

- Os testes de ponta a ponta (`tests/test_e2e.py`) compilam um `iped-webapi.jar` falso (`tests/fixtures/fakewebapi`). Ele aceita os mesmos parâmetros, escreve as mesmas mensagens de erro e responde `GET /sources` no mesmo formato.
- `tests/test_quality.py` verifica as regras da especificação: no máximo 1000 linhas por arquivo e complexidade ciclomática no máximo 10 por função.
- `tools/make_screenshots.py` executa a ferramenta contra um IPED falso e grava as capturas de tela. Os casos nas capturas são fictícios.

### Arquitetura

```
src/iped_launcher/
  domain/    regras puras, sem sistema operacional: modelos, nomes, validação, versões, erros, pergunta para IA
  services/  arquivos, processos, rede, Java, jar, UAC, winget, verificação prévia
  ui/        PySide6: painéis, diálogos, controle da execução
```

O código e os comentários estão em inglês. O texto da interface está em português. A especificação completa está em [SPEC.md](SPEC.md).

## Licença

Licença MIT. Veja o arquivo [LICENSE](LICENSE).

Este projeto é independente do IPED. O IPED tem licença própria.

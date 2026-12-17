# IPED WebAPI Launcher

Interface gráfica para iniciar o `iped-webapi.jar` do IPED sem usar a linha de comando.

## O que a ferramenta faz

A janela tem 2 abas: **Servidor IPED** e **Log e diagnóstico**.

1. **Casos indexados**: você escolhe a pasta de um caso. A ferramenta sugere o nome (id) a partir do nome da pasta, e você pode editar esse nome. Se a pasta contém vários casos, a ferramenta pergunta: "Adicionar todos", "Escolher quais" ou "Cancelar".
2. **Localização do IPED**: a ferramenta procura o `iped-webapi.jar` em `C:\iped`. Se não encontra, ela varre todos os discos locais (você pode cancelar a varredura). Você também pode informar o caminho manualmente.
3. **Rede do servidor**: o modo automático usa `0.0.0.0:8080`. No modo manual você digita o IP e a porta, e pode salvar essa configuração com um nome.
4. **Iniciar servidor**: a ferramenta verifica tudo antes de iniciar (casos, nomes, jar, Java, IP, porta e versões). Depois executa o jar sem janela de console, mostra o log ao vivo e testa `GET /sources` até a API responder.
5. **Diagnóstico**: quando o servidor falha, a ferramenta identifica o erro, explica a causa e mostra o botão **Corrigir** quando existe uma correção automática.
6. **Requisições no log**: cada pesquisa ou download feito na API (por um agente de IA, pelo navegador ou por outro programa) aparece no log ao vivo, com hora, caminho, status, tempo e IP. A opção fica em Rede do servidor › Avançado.
7. **Modo escuro e modo claro**: o botão no cabeçalho alterna o tema. A escolha fica salva.
8. **Copiar pergunta para IA**: o botão copia um texto completo (ambiente, comando, casos, erros e log) para você colar no ChatGPT, Claude, Gemini ou outra IA.

### Correções automáticas

| Problema | Correção |
|---|---|
| Java ausente ou anterior ao 11 | `winget install --id EclipseAdoptium.Temurin.11.JDK --exact` com permissão de administrador (UAC) |
| Sem winget | Abre a página de download do Temurin 11 |
| Porta ocupada | Usa a próxima porta livre |
| IP que não pertence à máquina | Usa `0.0.0.0` |
| Caso sem índice ou pasta inexistente | Remove o caso da lista |
| Nome de caso repetido ou inválido | Renomeia automaticamente |
| Casos de outra versão do IPED/Lucene | Inicia um servidor por versão, e cada servidor usa o jar e o JRE do próprio caso |
| Falta de memória (`OutOfMemoryError`) | Aumenta `-Xmx` (até 75% da RAM) |
| `-Xmx` inválido | Volta para a memória automática |
| Acesso negado | Reinicia a ferramenta como administrador |
| Jar fora da pasta `lib` / jar não encontrado | Escolher o jar ou varrer os discos |

A lista completa está em [SPEC.md](SPEC.md), seções 3 e 4.

## Usar

Execute `IPED-WebAPI-Launcher.exe`. Não é necessário instalar nada. A configuração fica em `%APPDATA%\IpedWebApiLauncher\config.json`.

## Gerar o .exe

**Opção 1: Windows local.** Instale o Python 3.10 ou superior (python.org) e execute:

```bat
build.bat
```

O resultado fica em `dist\IPED-WebAPI-Launcher.exe`. O script cria um ambiente virtual, instala as dependências, executa os testes e gera o executável.

**Opção 2: GitHub Actions.** Envie o projeto para um repositório no GitHub. O workflow `.github/workflows/build.yml` executa os testes no Windows e publica o `.exe` como artefato.

## Desenvolvimento

```bash
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python -m pytest -q   # 212 testes
python -m iped_launcher                          # executa a partir do código-fonte (com src no PYTHONPATH)
```

- Os testes de ponta a ponta (`tests/test_e2e.py`) compilam um `iped-webapi.jar` falso (`tests/fixtures/fakewebapi`). Ele aceita os mesmos parâmetros, escreve as mesmas mensagens de erro e responde `GET /sources` no mesmo formato. Esses testes precisam de um JDK.
- `tests/test_quality.py` verifica as regras da especificação: no máximo 1000 linhas por arquivo e complexidade ciclomática no máximo 10 por função.
- `tools/make_screenshots.py` executa a ferramenta real contra um IPED falso e salva os screenshots.

### Arquitetura

```
src/iped_launcher/
  domain/    regras puras, sem sistema operacional: modelos, nomes, validação, versões, erros, pergunta para IA
  services/  arquivos, processos, rede, Java, jar, UAC, winget, verificação prévia
  ui/        PySide6: painéis, diálogos, controle da execução
```

O código e os comentários estão em inglês. O texto da interface está em português.

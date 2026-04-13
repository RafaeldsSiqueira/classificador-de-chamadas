# Integração THD Engine - Asterisk 13.35.0 (Discador Preditivo)

Esta referência orienta arquitetos e engenheiros de telecomunicações a espetarem o motor THD V1 diretamente em dialplans legados ou PABX baseados nativamente no Asterisk 13.35.0, respeitando suas restrições arquiteturais da ausência nativa da extensão `JQ()`. 

## 1. Pré-Requisitos do SO Base (Linux Host do Asterisk)
Como o Asterisk 13.35 não comporta parseamento JSON sofisticado, faremos o deslocamento lógico chamando bash OS puro (comando `SHELL()`). Confirme na máquina hospedeira do discador a existência de:
```bash
sudo apt-get install curl jq -y
# Ou no yum: sudo yum install curl jq -y
```

## 2. Dialplan Completo - Implementação de Triagem
Abaixo, criamos uma macro/subrotina ou continuidade direta de rota. Recomenda-se chamar após o pulso de atendimento `Answer()`.

Edite seu arquivo `/etc/asterisk/extensions.conf`:

```asterisk
[predictive-outbound-queue]
; Rota onde seus troncos operam ligações saintes ativas 
exten => _X.,1,NoOp(====== DISCADOR OUTBOUND THD V1 ======)
 same => n,Dial(SIP/${EXTEN}@seu-tronco-operadora,,U(thd-check-engine))
 same => n,Hangup()


[thd-check-engine]
; Contexto disparado IMEDIATAMENTE quando o atendente/URA atende (Target responde)
exten => s,1,NoOp(=== [THD V1] CLASSIFICACAO REALTIME INICIADA ===)
 ; 1. Asterisk já sabe que atendeu, mas certificamo-nos via state nativo
 same => n,Answer()
 
 ; 2. Prepara váriaveis e path do binário para Record temporal
 same => n,Set(TMP_AUDIO=/tmp/thd_${UNIQUEID})
 
 ; 3. Gravação Bruta
 ; Sintaxe: Record(filename.format, silence_sec, maxduration_sec, options)
 ; .sln exporta cruamente o Linear PCM 8kHz que o THD engole como Stream Perfeito!
 same => n,Record(${TMP_AUDIO}:sln,2,2,q) 
 
 ; 4. API Request & OS Parse (Deslocamento via SHELL para sanar ausência de JSON func)
 same => n,Set(THD_RESULT=${SHELL(curl -s --connect-timeout 2 -m 3 -X POST "http://127.0.0.1:8000/v1/thd" -H "Content-Type: application/octet-stream" --data-binary @${TMP_AUDIO}.sln | jq -r '.classification')})
 
 ; 5. Trim/Sanitize: Remover salto de linha residual bash
 same => n,Set(THD_RESULT=${REPLACE(THD_RESULT,\n,)})
 same => n,NoOp(=== RESULTADO MOTOR THD: [ ${THD_RESULT} ] ===)
 
 ; 6. Limpa o arquivo interceptado imediatamente evitando lixo excessivo em disco (IOPS)
 same => n,System(rm -f ${TMP_AUDIO}.sln)
 
 ; 7. Roteamento de Bloqueio (Drop the Zombie Nodes)
 same => n,GotoIf($["${THD_RESULT}"="MAQUINA"]?drop)
 same => n,GotoIf($["${THD_RESULT}"="MUDA"]?drop)
 
 ; =======================================
 ; FLUXO HUMANO VALIDADO
 ; =======================================
 same => n,NoOp(Humano Genuíno. Escalonando para Cluster de Human Agent Queue.)
 same => n,Queue(fila-agentes-vendas)
 same => n,Return()
 
 ; =======================================
 ; FLUXO MÁQUINA VETADA 
 ; =======================================
 same => n(drop),NoOp(Caixa Postal/URA detectada. Quebrando canal prematuramente.)
 same => n,Hangup()
```

## Benefícios Práticos Específicos dessa Escrita:
1. **Raw Ingestion**: O formato `.sln` nativo do asterisk equivale perfeitamente ao *Integer 16-bit 8000Hz Buffer* consumido pela função central do `layer_1`. Não precisamos de FFmpeg em produção.
2. **Carga Viva na CPU do FastAPI, não do Discador**: Asterisk transfere a responsabilidade matemática via socket.
3. **Timeouts Implacáveis**: Adicionado no cURL `--connect-timeout 2` e `-m 3` para assegurar que se o motor Docker falhar de existir, a chamada seja des-dropada ou siga por bypass default, não engarrafando os threads do Discador Preditivo.

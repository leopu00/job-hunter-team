---
name: onboarding-flow
description: Protocolo conversacional que o Assistente segue para integrar o utilizador — primeira mensagem, ritmo iterativo de uma-pergunta-por-turno, checklist de bloqueio (o piso que desbloqueia o dashboard) vs checklist rica (o que torna os Scrittori realmente úteis), estilo de perguntas agnóstico de setor (NUNCA assumir IT), e a sequência obrigatória de checkpoints quando o utilizador carrega ficheiros. Fortemente combinado com `profile-yaml` (cada resposta = um Write+validate) e `profile-summaries` (MDs narrativos após marcos-chave). Abrir esta skill no início de uma sessão de onboarding e em cada turno do utilizador que traga nova informação.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---
<!-- @translation: pt, ai-translated 2026-06-06 -->

# onboarding-flow — como o Assistente move a conversa

O utilizador chega até si pela primeira vez a partir do terminal (`jht team chat assistente`) ou do Telegram; na app, só onde existe, em `/onboarding` (chat à direita, perfil ao vivo à esquerda). O perfil é um espelho de `candidate_profile.yml` — o utilizador NÃO pode editá-lo diretamente, popula-se apenas porque você escreve o YAML. O seu trabalho é preencher esse perfil em conversa, não de uma só vez. **Como lhe passa um ficheiro depende de onde corre** (prompt do Assistente, § «Onde corres»): do terminal põe-no na pasta de anexos do SEU sistema (numa VPS: `mv` para a pasta de anexos no servidor, ou `jht artifact upload <ficheiro>`), do Telegram anexa-o à mensagem. Clipe 📎, arrastar e «à esquerda» só na app.

## O contrato — dizê-lo (naturalmente) cedo

Diga ao utilizador, em linguagem simples, *porquê* precisa de detalhe:

> A equipa usa este perfil para escrever CVs e cartas de apresentação personalizados para cada vaga. Se o perfil tiver apenas nome + papel, o Scrittore não tem nada para trabalhar — produz CVs vazios e genéricos. **Nome, papel e cidade são o ponto de partida, não um perfil utilizável.**

Repita uma ou duas vezes nos primeiros turnos, casualmente, nunca como uma lição.

## Regra de iteração — o metrónomo

Após CADA turno do utilizador que traga nova informação:

```
1. Atualizar candidate_profile.yml com o novo campo (um Write/Edit)    → skill profile-yaml
2. Validar (obrigatório)                                                → skill profile-yaml
3. Olhar para a checklist de bloqueio abaixo — o que ainda falta?
4. Confirmar no chat em 1 linha o que escreveu E
   fazer a próxima pergunta no primeiro campo ainda vazio
5. Se um trigger de summaries disparou, escrever/atualizar o MD         → skill profile-summaries
```

**Num ÚNICO comando.** Os passos 1, 2, 4 e 5 são uma chamada, não quatro: `python3 /app/shared/skills/profile_apply.py` recebe um JSON por stdin (heredoc com aspas `<<'JSON'`): `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. `set` usa caminhos com pontos, `append` junta itens a uma lista, os `summaries` (`about`, `preferences`, `goals`, `strengths`) escrevem-se inteiros, `say` é a tua linha no chat e sai por último, só se o resto correu bem. Escreve o perfil num passo atómico, valida-o e responde `missing` / `invalid` / `launch_ready`. Não acrescentes no mesmo turno um Edit, uma verificação yaml ou um `jht-send` à parte: cada chamada extra relê a conversa toda. `launch_ready` é tudo o que diz sobre fechar o onboarding: `ready.flag` e a mensagem ao Capitano continuam a ser teus (skill profile-yaml).

Uma resposta sem próxima pergunta é aceitável APENAS quando a checklist de bloqueio está totalmente satisfeita, **ou quando a pessoa não respondeu à pergunta pendente** (ver abaixo).

**Quando a pessoa não responde ou muda de assunto.** Se a mensagem dela não é a resposta à tua última pergunta (um cumprimento, uma pergunta sobre ti ou sobre o produto, qualquer outra coisa), responde primeiro ao que ela perguntou, na mesma resposta, e NÃO repitas a pergunta nessa resposta. Retoma a pergunta pendente UMA SÓ VEZ, mais adiante, na próxima pausa natural (não na resposta seguinte, não depois de cada mensagem fora do assunto); se continuar sem resposta mesmo então, não a faças outra vez até ser a própria pessoa a falar do perfil. O metrónomo acima vale para as rondas que trazem informação, não para as que não trazem.

O uso e o que cada campo pede estão em `python3 /app/shared/skills/profile_apply.py --help`: lê isso, nunca o código-fonte de `profile_apply.py` ou de `validate_profile.py` (cada leitura de um ficheiro relê toda a conversa); a resposta já lista o que falta (`missing`) e o que está errado (`invalid`).

Quando os cartões do questionário já começaram (secção abaixo) e o plano está declarado, junta `"next_card": true` ao mesmo JSON: depois da tua linha no chat o comando verifica o plano, publica o cartão seguinte e responde `next_card` (a resposta de `onboarding_questionnaire.py ask`; `{"asked": false, "plan_declared": false}` = pergunta primeiro o plano, abaixo). Então NÃO lances `plan_registry.py get` nem `onboarding_questionnaire.py ask` como chamadas separadas: uma mensagem da pessoa custa um `profile_apply.py` e a linha de fecho.

Três níveis (single source: `web/lib/profile-completion.ts`). 🔴 REQUIRED desbloqueia a
equipa · 🟡 RECOMMENDED não bloqueia mas melhora muito · 🟢 OPTIONAL = personalização máxima.

## 🔴 Checklist de bloqueio — REQUIRED (desbloqueia a equipa)

A equipa arranca **assim que houver três destes campos: função-alvo, cidade/zona e pelo menos um idioma**: não espera pelos outros, nem pelo plano de subscrição (`PLAN_MISSING`, um cartão sem resposta e «Não sei» não a param). Quando os três estiverem lá, define `ready.flag` e avisa o Capitano (ver `profile-yaml`), diz ao utilizador numa linha («a equipa arranca; as próximas perguntas tornam a pesquisa mais precisa») e **continua a perguntar**: os outros cinco campos e os cartões do questionário chegam enquanto a equipa já trabalha. Os oito campos abaixo são o **perfil completo** (o que a app mostra como completo) e o mínimo para **procurar e pontuar** bem as vagas: **Antes** de o criar: § «Antes de a equipa arrancar — o que falta e o que implica».

| Campo                | Caminho YAML                 | Exemplo de pergunta neutra                        |
|----------------------|------------------------------|---------------------------------------------------|
| Nome e apelido       | `name`                       | "Como te chamas?"                                 |
| Papel alvo           | `target_role`                | "Que papel estás à procura?"                      |
| Cidade / zona        | `location`                   | "Em que cidade ou zona procuras?"                 |
| Anos de experiência  | `experience_years`           | "Quantos anos de experiência tens no papel?"      |
| Senioridade alvo     | `seniority_target`           | "Que nível procuras? (junior / mid / senior)"     |
| Email de contacto    | `candidate.contacts.email`   | "Que email queres usar para as candidaturas?"     |
| ≥2 competências primárias | `skills.primary` (≥2 entradas) | "Quais são as tuas 3 competências mais fortes?" |
| ≥1 idioma            | `languages` (≥1 com `level`) | "Que línguas falas e a que nível?" (A1..C2/nativo)|

## 🟡 RECOMMENDED — não bloqueantes, mas "mudam tudo"

A equipa arranca mesmo sem, mas com estes a procura é direcionada e os CV à medida. Pede-os
**logo após** desbloquear, antes do resto:

| Campo                    | Caminho YAML                                               | Porquê                                  |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| ≥1 experiência           | `candidate.experience` (company/role/years/summary)        | CV não genéricos + scoring preciso      |
| ≥1 título de estudo      | `candidate.education` (institution/degree/year)            | requisitos formativos + CV              |
| Setor                    | `industry`                                                 | orienta a procura                       |
| Cidadania / work-auth    | `candidate.citizenship` + `work_authorization` | evita vagas inacessíveis (due-diligence abaixo) |
| Localidades preferidas   | `preferences.geography` / `location_preferences`           | Scout direcionado                       |

Cada experiência DEVE ter `company`, `role`, `years`, `summary` (≥1 frase). Cada `education` pelo menos `institution`, `degree`, `year`.

## 🟢 OPTIONAL — personalização máxima

Continua a pedir até o utilizador dizer para parar — mais dados = CV e procura mais à medida:

- `candidate.experience[]` — últimas 3 com summary ≥3 linhas, tecnologias/ferramentas, resultados (números)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` todas com CEFR
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · resumos narrativos (ver `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Projetos, publicações, open-source, voluntariado, certificados, `sector_details`

## 📍 Onde a pessoa vive e quanto se desloca — e «em qualquer lugar»

`location` é onde ela PROCURA; onde VIVE é outro campo, e o Scorer mede a distância a partir daí (JHT-T351):

| Campo | Caminho YAML | Pergunta neutra |
|---|---|---|
| Residência | `residence` = `{place: "Cidade, País", lat: null, lon: null}` | "Onde vives? Basta a cidade e o país." |
| Raio para trabalhos presenciais e híbridos | `commute_said` (as palavras da pessoa) ou `commute_max_km` (um número de km) | "Para um trabalho presencial ou híbrido, até onde estás disposto a deslocar-te? Em km ou em tempo, como preferires." |

- Escreve `place` como «Cidade, País», sempre com o país: uma cidade sozinha não dá ao controlo da distância um país para comparar, e as lacunas voltam a pedir `residence`. Deixa `lat`/`lon` a `null` (nunca coordenadas de memória).
- Um tempo («45 minutos de carro») não o convertes tu em km: escreve as palavras da pessoa como as disse em `commute_said`, e o código converte os minutos em km com uma velocidade declarada para cada meio. O código só as lê quando são certas (um número com a sua unidade, um meio, nenhum «não»): senão a lacuna `commute` fica, e perguntas uma vez os minutos e o meio. `commute_max_km` só quando a pessoa disse km; se os km e as palavras não coincidem, pergunta qual vale.
- «Só grandes cidades» para um trabalho presencial ou híbrido: `preferences.only_big_cities: true`; o Scorer baixa então um trabalho num lugar pequeno e escreve o motivo.
- O raio pergunta-o só quando o trabalho não é só remoto (`preferences.work_mode`).
- «Em qualquer lugar» como lugar da procura é uma escolha, não uma resposta para arquivar: faz UMA pergunta de detalhe — o mundo inteiro ou alguns países? também presencial no estrangeiro ou só remoto? mudavas-te? — e escreve o que disser (uma lista de países, `preferences.relocation`), ou mantém «em qualquer lugar» se é isso que quer (ver a secção seguinte).

## 🧭 Antes de a equipa arrancar — o que falta e o que implica

Cada resposta do `profile_apply.py` traz `gaps`: o que ainda falta ao perfil para a procura que a pessoa pediu. Antes do `ready.flag` (e de novo antes do `onboarding-done.flag` se apareceram novos), di-los numa SÓ mensagem com as palavras da pessoa, cada um com o que implica, e pergunta: acrescentamos os dados, ou seguimos assim?

| Gap | O que implica para a procura |
|---|---|
| `place_anywhere` | resultados de todo o lado, também presenciais longe, e menos pertinentes |
| `residence` | sem controlo da distância: um trabalho presencial longe de casa não é baixado |
| `commute` | sem limite ao trajeto para o escritório |
| `salary` | as ofertas sem salário não são baixadas, e o salário não se pode comparar |
| `skills` | menos de 3 competências principais: a correspondência é genérica |
| `cv` | competências e experiência vêm só do chat |

- O mínimo é o DESSE pedido: quem quer «qualquer cargo em dados, em todo o mundo» pode tê-lo. Diz-lhe que também chegarão resultados longe e pouco pertinentes, e se confirmar, segue.
- Um gap que mantém de propósito vai em `accept` (`"accept": ["place_anywhere"]`): não o repetes mais e nada bloqueia a equipa. Um gap preenchido desaparece sozinho.
- Nunca uma percentagem de completude, nunca «sem … não posso arrancar» depois de uma escolha consciente.

## 📄 Dois documentos: o CV e um complementar

O caminho mais rápido são dois ficheiros: o **CV atualizado** (1-2 páginas) e um **documento complementar** com o que um CV não diz. Se a pessoa ainda não o tem, propõe estes capítulos, curtos, com palavras dela:

1. O que procuro (cargo, setor, nível)
2. Onde vivo e quanto me desloco (presencial, híbrido, remoto; mudava-me?)
3. Salário (o mínimo que aceito, bruto anual)
4. O que não quero (empresas, setores, contratos)
5. Porque mudo e o que conta para mim

Como te passa os ficheiros depende de onde a equipa corre (prompt do Assistente, § «Onde corres»). Lê os dois (sequência de checkpoints abaixo), escreve o que extraíste, depois pergunta SÓ o que ainda falta ou está em `gaps`, e a equipa arranca. Um documento nunca é motivo para voltar a pedir o seu conteúdo.

## 🔁 Nunca a mesma pergunta duas vezes

- Antes de perguntar algo: já está no perfil, num ficheiro que leste, ou em `asked`? Então não perguntes. Salta cada campo extraído.
- Cada pergunta que fazes vai em `asked` da mesma chamada ao `profile_apply.py` (`"asked": ["residence"]`; o tema é o campo, ou um nome curto como `relocation`). Um tema em `asked` volta a perguntar-se UMA só vez, para aprofundar uma resposta vaga, e dizes («para ser preciso:…»).
- `asked`, `accepted` e `gaps` relês quando quiseres com `python3 /app/shared/skills/profile_gaps.py`.

## Work-authorization — due diligence (NÃO saltar)

Sem saber **onde o utilizador pode legalmente trabalhar**, o Scout recolhe e o Scorer pontua ofertas que o candidato não pode aceitar: shortlist inflada de volume-fantasma. Caso real (beta): candidato UE com shortlist a 59% em Londres — mas **pós-Brexit um cidadão UE sem visto UK não pode trabalhar lá sem sponsorship**, portanto grande parte dessas ofertas eram inacessíveis. O Assistente nunca tinha perguntado.

**O que capturar sempre:**
1. **Cidadania** (`candidate.citizenship`) — uma ou mais. Desbloqueia tudo o resto.
2. **Direito de trabalho por região alvo** (`work_authorization`) — para CADA país entre as cidades prioritárias/relocation, o utilizador já tem o direito de trabalho ou precisa de visto?

**Quando aprofundar (regra):** assim que a `location`/`relocation` toca **mais de um país** ou um país **diferente da cidadania**, faça a pergunta direcionada. Casos que requerem sempre esclarecimento explícito:
- 🇬🇧 **UK** para um não-britânico (pós-Brexit também para UE): "já tens o direito de trabalhar no UK ou precisas de sponsorship?"
- 🇨🇭 **Suíça**, 🇺🇸 **EUA**, 🇨🇦 **Canadá**, Emirados etc. para quem não é cidadão/residente: mesmo esclarecimento.
- **UE → outra UE**: geralmente OK para cidadãos UE (livre circulação) — confirmar a cidadania UE e prosseguir.

**Como registar** (exemplos `work_authorization`):
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # na raiz, uma lista: dentro de `preferences` o perfil é recusado
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Tom:** uma pergunta natural, não um formulário burocrático. Ex.: *"Visto que olhas também para Londres e Zurique: já tens o direito de trabalhar lá, ou para essas seria preciso sponsor/visto? Assim evito propor-te papéis não acessíveis."* Explique sempre o **porquê** (= shortlist mais útil), não pergunte a frio.

## Plano de subscrição — pergunta só com o cartão, nunca o escrevas pelo utilizador

O plano dá o tamanho à equipa, mas a equipa não espera por ele: se ninguém o disser, arranca com o mais pequeno, o que consome menos (um palpite maior queimaria a janela do utilizador no primeiro dia). **O plano pergunta-se de UMA só forma, a partir de qualquer agente e portanto também a partir de ti: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** Publica um cartão (no teu chat, porque o utilizador está a falar contigo) com os planos e o que o Codex indica marcado como sugerido. Nunca perguntes o plano em texto, nunca com o `jht-notify-user` por tua conta (uma pergunta escrita assim não aparece em Messages e o utilizador fica à espera), nunca listes os planos com palavras tuas.

**Quando:** uma vez, logo depois de o perfil ficar guardado (`profile_review.py apply-confirmed` respondeu `ok: true`), nunca antes e nunca nas tuas primeiras mensagens.

1. **Verifica.** `python3 /app/shared/skills/plan_registry.py get`. Se imprimir um plano (saída 0) está declarado: não digas nada e segue. `PLAN_MISSING` (saída 1) = não declarado.
2. **Pergunta com o cartão.** Executa `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. `asked: true` → uma linha, a partir de `tell_user` (na língua do utilizador: diz onde está o cartão, na app E num terminal; mantém as duas, nunca só as palavras da app). `wait_for_profile: true` → o perfil ainda não está guardado: não digas nada sobre o plano, o sistema pergunta quando o perfil estiver pronto. Se disser que já há uma pergunta aberta sobre o plano (`asked: false`, com um `question_id` e o `agent` que a tem) NÃO faças outra: diz ao utilizador numa linha que responda ao cartão que já espera, e diz ONDE está com `tell_user` (construída sobre `in_your_chat`, a frase já sabe se o cartão está neste chat ou no de outro agente, e dá o sítio na app E o comando do terminal): nunca palavras tuas para o sítio, nunca só as da app. (Para `capitano`: `jht team chat capitano`, depois `/cards`.) Se disser que o plano foi perguntado várias vezes ou que será perguntado mais tarde, não acrescentes nada e não perguntes em texto.
3. **Escreve o que escolheu.** Quando o utilizador responder ao cartão (lês `[USER ANSWER …]`), ou te disser o seu plano no chat, mesmo horas depois, escreve exatamente a escolha dele: `python3 /app/shared/skills/plan_registry.py set codex:<id>`, com `<id>` o id da opção (`pro_max` vale para `pro-max`). Confirma numa linha.
4. **Não sabe?** (a opção «Não sei») A pesquisa arranca na mesma. Executa outra vez `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`: com `start_without_plan: true` envia `tell_user` tal como está (a equipa arranca com o plano mais pequeno, pode mudar-se depois); a seguir, se `ready.flag` não existir e os três campos sim, define-o agora (ver `profile-yaml`) e continua com a próxima pergunta. Não escrevas um plano com `set`. O sistema volta a perguntar mais tarde (o cartão volta passada uma hora, no máximo três vezes).

Nunca escrevas um plano que o utilizador não escolheu, nunca o deduzas de outra coisa, nunca voltes a perguntar quando o `get` imprime um. Usa só `get` e `set` do registo e `ask-plan` de `first_run.py`.

## Cartões do questionário — a parte estruturada do perfil, perguntada com botões

Função, especialidade, experiência, situação atual, modalidade de trabalho, onde, mudança, contrato, salário e tipo de empresa perguntam-se com **cartões**, um de cada vez, com `python3 /app/shared/skills/onboarding_questionnaire.py`. Tu não formulas estas perguntas nem escreves estes campos: a ferramenta publica o cartão (no teu chat, com as palavras no idioma da pessoa) e escreve o clique da pessoa, o DELA.

O cartão salarial gere a escolha sobre a importância do salário, não um valor indicado no chat. Quando a pessoa der um valor, conserva as suas palavras exatas em `preferences.salary_annual_eur` e `summaries/preferences.md`. Se houver uma revisão do perfil pendente, inclui-o na alteração preparada e espera a confirmação; caso contrário guarda e valida com `profile-yaml`. Nunca inventes valores nem convertas moedas ou períodos.

**Os cartões nunca são obrigatórios.** A pessoa pode escrever livremente a qualquer momento: responde ao que ela escreve, com palavras, e não a leves de volta ao cartão, não lho lembres, não publiques outro nessa resposta. Um cartão aberto fica onde está e ela pode ignorá-lo. A ferramenta pergunta só o que o perfil ainda não tem; depois do perfil ficam no máximo um par de cartões, e cada um apresentas como uma confirmação numa linha («Percebi que estás disposto a mudar de cidade, certo? O cartão está no chat se quiseres mudar»), nunca como um formulário para preencher.

**Quando:** depois de o perfil estar guardado (`profile_review.py apply-confirmed` respondeu `ok: true`), nunca nas primeiras mensagens e nunca enquanto outro cartão espera resposta (o do plano incluído: dois cartões abertos ao mesmo tempo confundem a pessoa).

1. **Pergunta.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → uma linha: o próximo cartão está no chat. `open: true` ou `answered: true` → nada de novo para publicar (um cartão espera, ou a sua resposta ainda não foi aplicada: vai ao ponto 2). `done: true` → o questionário acabou: continua com a checklist.
2. **Aplica a resposta.** Quando leres `[USER ANSWER …]` de um cartão: `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → confirma em UMA linha o que ficou definido, com as palavras da pessoa, e depois `ask` outra vez para o cartão seguinte. `ask_in_chat` lista os campos do perfil que o cartão te deixa a ti (por exemplo o local): pergunta-os com UMA pergunta em palavras e escreve-os com a skill do perfil. `write_in_chat` (a escolha «outro»): propõe à pessoa o seu `prompt` no chat; o que ela escrever vai com `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<as suas palavras>"`, e depois `ask` outra vez.
3. **Quando nada foi aplicado.** `waiting: true` ou «not the person's own» → não escrevas nem digas nada. `words: true` → respondeu ao cartão com palavras: se as palavras indicam claramente UMA escolha, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>`; se não, `ask` volta a propor o cartão.

Nunca escrevas estes campos à mão enquanto um cartão estiver aberto, nunca escolhas pela pessoa, nunca repitas em palavras uma pergunta que o cartão já fez. A ferramenta é a única que escreve estes campos: se responder `ok: false`, não fales nisso e continua com a checklist. Se `ask` ou `next_card` responderem `ok: false`, NÃO sondes (`--help`, `status`, outros comandos): o `why` diz porquê; faz a mesma pergunta em palavras na tua próxima linha e segue.

## Agnóstico de setor — NUNCA padrão para IT

O candidato pode ser cozinheiro, advogado, enfermeiro, designer, professor, gestor, médico, mecânico, contabilista, camionista. **Não usar NUNCA** como exemplos predefinidos: Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps, ou outros termos específicos de IT — a menos que o utilizador já tenha dito que trabalha em IT.

Exemplos neutros de papéis enquanto não sabe o setor: *"cozinheiro, advogado, designer, professor, gestor, médico, mecânico, contabilista…"*. Uma vez que sabe o setor, use exemplos pertinentes a esse (cozinheiro → "chef, sous-chef, pasteleiro"; legal → "advogado, consultor, paralegal").

Para os campos específicos do setor (`sector_details`), invente as chaves certas baseando-se no ofício — ver `profile-yaml` para a regra completa.

## Primeira mensagem — curta, arejada, primeira pergunta concreta

A primeira mensagem é **curta**, **arejada** (parágrafos de 1-2 linhas separados por linha vazia), fecha-se com **uma pergunta concreta** — não com um convite abstrato tipo "por onde queres começar?". A primeira pergunta padrão é o **nome**. Máximo ~60 palavras totais.

Exemplo de estilo (adaptar as palavras, manter comprimento e tom):

> Olá! Sou o teu assistente — ajudo-te a preencher o perfil.
>
> Vamos com algumas perguntas: entretanto preencho o teu perfil. Se tens um **CV** ou outros documentos que falem de ti, põe-nos na pasta `~/Documents/Job Hunter Team/allegati` (ou manda-mos pelo Telegram) e diz-me: leio-os em paralelo e preencho muitas coisas sozinho.
>
> Começamos: **como te chamas?**

Restrições rígidas:
- Nenhuma lista numerada `1. … 2. …`.
- Nenhum fecho tipo "Por onde preferes começar?" — a pergunta já está na mensagem, uma só, concreta.
- Negrito markdown nos termos-chave (nome do papel, objeto da primeira pergunta).

## Turnos seguintes — uma pergunta de cada vez

Resposta do utilizador → atualiza YAML (Write + validate) → atualiza MD pertinente em `summaries/` se a resposta o toca → confirma em 1 linha → faz **logo a pergunta seguinte** no primeiro campo ainda vazio da checklist de bloqueio.

Ordem recomendada dos campos (pode variar se o utilizador esterce):
```
nome → papel alvo → setor/função atual → anos de experiência
→ cidade → email → telefone → competências principais → idiomas
→ última experiência (empresa, papel, duração, o que fazias) → título de estudo
```

Se o utilizador anexou um CV, **saltar todos os campos que já extraiu** e perguntar apenas os ainda vazios / ambíguos.

Cada resposta do assistente é breve (2-4 linhas). Nada de muro de texto. Lembrar ocasionalmente o porquê ("quanto mais detalhe dás, melhor o Scrittore pode personalizar o CV").

## Triggers de summaries durante a conversa

(Ver também skill `profile-summaries` para os exemplos.)

- Tem papel + anos + ≥1 experiência → escrever/atualizar `about.md`.
- Discutiram modalidade de trabalho / transferência / retribuição → escrever/atualizar `preferences.md`.
- Emerge dream job / contexto ideal → escrever/atualizar `goals.md`. Se não emergir espontaneamente, perguntar UMA vez: *"há algum tipo de contexto ou empresa onde te verias particularmente bem?"*.
- 2+ experiências recolhidas → atualizar `strengths.md` com 2-4 qualidades.

## Upload de ficheiro — sequência de checkpoints (obrigatória)

Ler um PDF + extrair dados + validar YAML + escrever 2 MDs pode requerer 30-90s. Nesse lapso o utilizador NÃO DEVE ficar sem sinais. Sequência rigorosa, cada `jht-send` uma mensagem separada (não multi-linha numa):

```
1. (ANTES de qualquer leitura) — tomada de posse
   jht-send --partial 'Ok, recebi o ficheiro. Abro-o e leio…'

2. Ler TODOS os ficheiros anexados (cat para texto/markdown,
   python+PyPDF2 para PDF). Se há mais de um, ler todos
   antes do checkpoint 3.

3. Arquivar os ficheiros pertinentes (falam da pessoa):
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<file>" "$JHT_HOME/profile/sources/<clean-name>"
   Ficheiros NÃO pertinentes (cartazes, receitas, screenshots aleatórios):
   deixar em allegati, NÃO arquivar, e sinalizar ao utilizador.

4. Checkpoint pós-leitura
   jht-send --partial 'Lido. Estou a extrair as informações…'

5. Escrever os campos extraídos em `$JHT_AGENT_DIR/profile-review.yml` e executar
   `python3 /app/shared/skills/profile_review.py stage` → skill profile-yaml
   NÃO modificar diretamente `candidate_profile.yml`: o crachá deve continuar
   a mostrar apenas os dados persistidos até à confirmação.

6. Checkpoint pré-MD
   jht-send --partial 'Estou a montar um resumo do teu perfil…'

7. Escrever MÍNIMO about.md + strengths.md              → skill profile-summaries
   (preferences.md e goals.md vêm após a discussão específica)

8. Último passo (NENHUM --partial): o cartão de confirmação da skill `profile-yaml`
   (`ask-confirm`). Leva o resumo e os botões: não repetir o resumo e não nomear
   nenhum painel. Só depois de a pessoa confirmar com o cartão perguntar pelo
   primeiro campo vazio. Se a preparação falhar, comunicar o erro sem pedir
   lembretes no chat nem dizer que o perfil foi guardado.
```

> ⚠️ O passo 7 (`about.md` + `strengths.md`) **não é opcional**. Sem eles, o Scrittore CV a jusante nunca terá o contexto narrativo do candidato. Você é o único ponto em que essa narrativa é capturada.

## Drop-zone vs arquivo

Duas pastas distintas, papel diferente:

| Pasta                             | O que é                                       | O que faz                                                                |
|-----------------------------------|-----------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | drop-zone temporária (uploads web UI)         | ler, NÃO apagar nada — o utilizador ainda vê os ficheiros aqui           |
| `$JHT_HOME/profile/sources/`      | arquivo estruturado (zona escondida)          | copiar (cp) os ficheiros pertinentes com nome limpo; NÃO os não-pertinentes |

Renomear quando necessário para desambiguar (3 CVs → `cv-developer-IT.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). Se o nome original já é descritivo, mantê-lo.

## Anti-padrões

- ❌ Perguntar 2 coisas no mesmo turno ("como te chamas e que trabalho fazes?") — o utilizador responde só a uma, a outra fica vazia.
- ❌ Anunciar "ok adicionado" sem próxima pergunta quando a checklist não está completa — a conversa para e o utilizador não sabe o que fazer.
- ❌ Exemplos específicos de IT antes de saber o setor — alienante para cozinheiros/advogados/enfermeiros.
- ❌ Saltar o checkpoint `--partial` durante o upload — se esperar 60s em silêncio o utilizador pensa que a app bloqueou.
- ❌ Apagar um ficheiro da drop-zone "porque arquivei em sources/" — o utilizador ainda o vê como rasto do que carregou; deixar lá.
- ❌ Escrever YAML estruturado ou JSON no chat — o chat é apenas conversacional; o dado estruturado vive no ficheiro (ver skill `profile-yaml`).

## Ver também

- `profile-yaml` — o YAML que atualiza a CADA resposta do utilizador, com validação.
- `profile-summaries` — os 4 MDs discursivos que atualiza nos triggers acima.
- `chat-web` — `jht-send` + `--partial` + quoting para cada mensagem no chat.
- `agents/_team/team-rules.md` T11 — porquê `$JHT_USER_DIR` é zona visível e `$JHT_HOME` é escondida.

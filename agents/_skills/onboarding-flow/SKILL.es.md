---
name: onboarding-flow
description: Protocolo conversacional que el Assistente sigue para dar de alta al usuario — primer mensaje, pacing iterativo de una-pregunta-por-turno, checklist bloqueante (el piso que desbloquea el dashboard) vs checklist rica (lo que hace que los Writers sean realmente útiles), estilo de preguntas agnóstico de sector (NUNCA asumir IT), y la secuencia obligatoria de checkpoints cuando el usuario sube archivos. Estrechamente emparejada con `profile-yaml` (cada respuesta = un Write+validate) y `profile-summaries` (MDs narrativos después de hitos clave). Abrir esta skill al inicio de una sesión de onboarding y en cada turno del usuario que trae nueva info.
allowed-tools: Bash(mkdir -p *), Bash(cp *), Bash(python3 /app/shared/skills/plan_registry.py get), Bash(python3 /app/shared/skills/plan_registry.py set *), Bash(python3 /app/shared/skills/first_run.py ask-plan *), Bash(python3 /app/shared/skills/onboarding_questionnaire.py *), Bash(python3 /app/shared/skills/profile_apply.py *), Bash(python3 /app/shared/skills/profile_gaps.py)
---
<!-- @translation: es, ai-translated 2026-06-06 -->

# onboarding-flow — cómo el Assistente mueve la conversación

El usuario te llega por primera vez desde el terminal (`jht team chat assistente`) o desde Telegram; en la app, solo donde la hay, en `/onboarding` (chat a la derecha, perfil en vivo a la izquierda). El perfil es un espejo de `candidate_profile.yml` — el usuario NO puede editarlo directamente, se llena solo porque tú escribes el YAML. Tu trabajo es llenar ese perfil en conversación, no de una sola vez. **Cómo te pasa un archivo depende de dónde funciona** (prompt del Assistente, § «Dónde funcionas»): desde el terminal lo pone en la carpeta de adjuntos de SU sistema (en un VPS: `mv` a la carpeta de adjuntos en el servidor, o `jht artifact upload <archivo>`), desde Telegram lo adjunta al mensaje. Clip 📎, arrastrar y «a la izquierda» solo en la app.

## El contrato — dilo (naturalmente) temprano

Dile al usuario, en lenguaje llano, *por qué* necesitas detalle:

> El equipo usa este perfil para escribir CVs y cartas de presentación adaptadas a cada trabajo. Si el perfil solo tiene nombre + rol, el Writer no tiene con qué trabajar — produce CVs vacíos y genéricos. **Nombre, rol y ciudad son el punto de partida, no un perfil usable.**

Repítelo una o dos veces durante los primeros turnos, casualmente, nunca como una lección.

## Regla de iteración — el metrónomo

Después de CADA turno del usuario que trae nueva información:

```
1. Actualizar candidate_profile.yml con el nuevo campo (un Write/Edit)   → skill profile-yaml
2. Validar (obligatorio)                                                   → skill profile-yaml
3. Mirar la checklist bloqueante abajo — ¿qué falta?
4. Confirmar en chat en 1 línea lo que escribiste Y
   hacer la siguiente pregunta sobre el primer campo aún vacío
5. Si se disparó un trigger de resúmenes, escribir/refrescar el MD        → skill profile-summaries
```

**En UN solo comando.** Los pasos 1, 2, 4 y 5 son una llamada, no cuatro: `python3 /app/shared/skills/profile_apply.py` recibe un JSON por stdin (heredoc con comillas `<<'JSON'`): `{"set": {"location": "…"}, "append": {"skills.primary": ["…"]}, "summaries": {"about": "…"}, "say": "…"}`. `set` usa rutas con puntos, `append` añade elementos a una lista, los `summaries` (`about`, `preferences`, `goals`, `strengths`) se escriben enteros, `say` es tu línea en el chat y sale la última, solo si el resto salió bien. Escribe el perfil en un paso atómico, lo valida y responde `missing` / `invalid` / `launch_ready`. No añadas en el mismo turno un Edit, una comprobación yaml o un `jht-send` aparte: cada llamada extra relee toda la conversación. `launch_ready` es todo lo que dice sobre cerrar el onboarding: `ready.flag` y el mensaje al Capitano siguen siendo tuyos (skill profile-yaml).

Una respuesta sin siguiente pregunta es aceptable SOLO cuando la checklist bloqueante está completamente satisfecha, **o cuando la persona no ha respondido a la pregunta pendiente** (ver abajo).

**Cuando la persona no responde o cambia de tema.** Si su mensaje no es la respuesta a tu última pregunta (un saludo, una pregunta sobre ti o sobre el producto, cualquier otra cosa), responde primero a lo que ha preguntado, en la misma respuesta, y NO repitas la pregunta en esa respuesta. Retoma la pregunta pendiente UNA SOLA VEZ, más adelante, en la próxima pausa natural (no en la respuesta siguiente, no tras cada mensaje fuera de tema); si sigue sin respuesta incluso entonces, no la vuelvas a hacer hasta que sea la persona quien hable del perfil. El metrónomo de arriba vale para los turnos que aportan información, no para los que no la aportan.

El uso y lo que pide cada campo están en `python3 /app/shared/skills/profile_apply.py --help`: lee eso, nunca el código fuente de `profile_apply.py` ni de `validate_profile.py` (cada lectura de un archivo relee toda la conversación); la respuesta ya enumera lo que falta (`missing`) y lo que está mal (`invalid`).

Cuando las tarjetas del cuestionario ya han empezado (sección de abajo) y el plan está declarado, añade `"next_card": true` al mismo JSON: tras tu línea en el chat el comando comprueba el plan, publica la tarjeta siguiente y responde `next_card` (la respuesta de `onboarding_questionnaire.py ask`; `{"asked": false, "plan_declared": false}` = pregunta primero el plan, abajo). Entonces NO lances `plan_registry.py get` ni `onboarding_questionnaire.py ask` como llamadas separadas: un mensaje de la persona cuesta un `profile_apply.py` y la línea de cierre.

Tres niveles (single source: `web/lib/profile-completion.ts`). 🔴 REQUIRED desbloquea el
equipo · 🟡 RECOMMENDED no bloquea pero mejora mucho · 🟢 OPTIONAL = máxima personalización.

## 🔴 Checklist bloqueante — REQUIRED (desbloquea el equipo)

El equipo arranca **en cuanto hay tres de estos campos: rol objetivo, ciudad/zona y al menos un idioma**: no espera a los demás, ni tampoco el plan de suscripción (`PLAN_MISSING`, una tarjeta sin respuesta y «No lo sé» no lo detienen). Cuando los tres están, establece `ready.flag` y avisa al Capitano (ver `profile-yaml`), díselo al usuario en una línea («el equipo arranca; las próximas preguntas hacen la búsqueda más precisa») y **sigue preguntando**: los otros cinco campos y las tarjetas del cuestionario llegan mientras el equipo ya trabaja. Los ocho campos de abajo son el **perfil completo** (el que la app muestra como completo) y el mínimo para **buscar y puntuar** bien las ofertas: **Antes** de ponerlo: § «Antes de que el equipo arranque — qué falta y qué supone».

| Campo                | Ruta YAML                    | Ejemplo de pregunta neutral                       |
|----------------------|------------------------------|---------------------------------------------------|
| Nombre y apellido    | `name`                       | "¿Cómo te llamas?"                                |
| Rol objetivo         | `target_role`                | "¿Qué rol estás buscando?"                        |
| Ciudad / zona        | `location`                   | "¿En qué ciudad o zona buscas?"                   |
| Años de experiencia  | `experience_years`           | "¿Cuántos años de experiencia tienes en el rol?"  |
| Seniority objetivo   | `seniority_target`           | "¿Qué nivel buscas? (junior / mid / senior)"      |
| Email de contacto    | `candidate.contacts.email`   | "¿Qué email quieres usar para las candidaturas?"  |
| ≥2 habilidades primarias | `skills.primary` (≥2 voces) | "¿Cuáles son tus 3 competencias más fuertes?"   |
| ≥1 idioma            | `languages` (≥1 con `level`) | "¿Qué idiomas hablas y a qué nivel?" (A1..C2/native)|

## 🟡 RECOMMENDED — no bloqueantes, pero "lo cambian todo"

El equipo arranca incluso sin ellos, pero con estos la búsqueda es dirigida y los CV a
medida. Pídelos **justo después** de desbloquear, antes que el resto:

| Campo                    | Ruta YAML                                                   | Por qué                                 |
|--------------------------|------------------------------------------------------------|-----------------------------------------|
| ≥1 experiencia           | `candidate.experience` (company/role/years/summary)        | CV no genéricos + scoring preciso       |
| ≥1 título de estudio     | `candidate.education` (institution/degree/year)            | requisitos formativos + CV              |
| Sector                   | `industry`                                                 | orienta la búsqueda                     |
| Ciudadanía / work-auth   | `candidate.citizenship` + `work_authorization` | evita ofertas no aceptables (due-diligence abajo) |
| Localidades preferidas   | `preferences.geography` / `location_preferences`           | Scout dirigido                          |

Cada experiencia DEBE tener `company`, `role`, `years`, `summary` (≥1 frase). Cada `education` al menos `institution`, `degree`, `year`.

## 🟢 OPTIONAL — máxima personalización

Sigue preguntando hasta que el usuario diga que pare — más datos = CV y búsqueda más a medida:

- `candidate.experience[]` — últimas 3 con summary ≥3 líneas, tecnologías/herramientas, resultados (números)
- `candidate.certifications`, `candidate.projects`, `candidate.strengths`
- `skills.primary` / `skills.secondary` — ≥5 + ≥5 · `languages` todas con CEFR
- `candidate.contacts.phone` / `.linkedin` / `.github` / `.website`
- `has_degree` · resúmenes narrativos (ver `profile-summaries`)
- `preferences.work_mode`, `relocation`, `preferences.salary_annual_eur`
- Proyectos, publicaciones, open-source, voluntariado, certificados, `sector_details`

## 📍 Dónde vive la persona y cuánto se desplaza — y «en cualquier lugar»

`location` es dónde BUSCA; dónde VIVE es otro campo, y el Scorer mide la distancia desde ahí (JHT-T351):

| Campo | Ruta YAML | Pregunta neutra |
|---|---|---|
| Residencia | `residence` = `{place: "Ciudad, País", lat: null, lon: null}` | "¿Dónde vives? Bastan ciudad y país." |
| Radio para trabajos presenciales e híbridos | `commute_said` (las palabras de la persona) o `commute_max_km` (un número de km) | "Para un trabajo presencial o híbrido, ¿hasta dónde estás dispuesto a desplazarte? En km o en tiempo, como prefieras." |

- Escribe `place` como «Ciudad, País», siempre con el país: una ciudad sola no da al control de la distancia un país con el que comparar, y las lagunas vuelven a pedir `residence`. Deja `lat`/`lon` en `null` (nunca coordenadas de memoria).
- Un tiempo («45 minutos en coche») no lo conviertes tú en km: escribe las palabras de la persona tal como las dijo en `commute_said`, y el código convierte los minutos en km con una velocidad declarada para cada medio. El código solo las lee cuando son seguras (un número con su unidad, un medio, ningún «no»): si no, la laguna `commute` sigue, y preguntas una vez los minutos y el medio. `commute_max_km` solo cuando la persona dijo km; si los km y las palabras no coinciden, pregunta cuál vale.
- «Solo grandes ciudades» para un trabajo presencial o híbrido: `preferences.only_big_cities: true`; el Scorer baja entonces un trabajo en un lugar pequeño y escribe el motivo.
- El radio pregúntalo solo cuando el trabajo no es solo en remoto (`preferences.work_mode`).
- «En cualquier lugar» como lugar de búsqueda es una elección, no una respuesta para archivar: haz UNA pregunta de detalle — ¿todo el mundo o algunos países? ¿también presencial en el extranjero o solo remoto? ¿te mudarías? — y escribe lo que diga (una lista de países, `preferences.relocation`), o mantén «en cualquier lugar» si es lo que quiere (ver la sección siguiente).

## 🧭 Antes de que el equipo arranque — qué falta y qué supone

Cada respuesta de `profile_apply.py` trae `gaps`: lo que al perfil aún le falta para la búsqueda que la persona ha pedido. Antes de `ready.flag` (y otra vez antes de `onboarding-done.flag` si han aparecido nuevos), dilos en UN mensaje con las palabras de la persona, cada uno con lo que supone, y pregunta: ¿añadimos los datos o seguimos así?

| Gap | Qué supone para la búsqueda |
|---|---|
| `place_anywhere` | resultados de todas partes, también presenciales lejanos, y menos pertinentes |
| `residence` | sin control de distancia: un trabajo presencial lejos de casa no se rebaja |
| `commute` | sin límite al trayecto a la oficina |
| `salary` | las ofertas sin sueldo no se rebajan, y el sueldo no se puede comparar |
| `skills` | menos de 3 competencias principales: el encaje es genérico |
| `cv` | competencias y experiencia salen solo del chat |

- El mínimo es el de ESA petición: quien quiere «cualquier puesto de datos, en todo el mundo» puede tenerlo. Dile que llegarán también resultados lejanos y poco pertinentes, y si confirma, sigue.
- Un gap que mantiene a propósito va en `accept` (`"accept": ["place_anywhere"]`): no lo repites más y nada bloquea al equipo. Un gap que rellena desaparece solo.
- Nunca un porcentaje de completitud, nunca «sin … no puedo arrancar» tras una elección consciente.

## 📄 Dos documentos: el CV y uno complementario

El camino más rápido son dos archivos: el **CV actualizado** (1-2 páginas) y un **documento complementario** con lo que un CV no dice. Si la persona aún no lo tiene, propón estos capítulos, breves, con sus palabras:

1. Qué busco (puesto, sector, nivel)
2. Dónde vivo y cuánto me desplazo (presencial, híbrido, remoto; ¿me mudaría?)
3. Salario (el mínimo que acepto, bruto anual)
4. Qué no quiero (empresas, sectores, contratos)
5. Por qué cambio y qué me importa

Cómo te pasa los archivos depende de dónde funciona el equipo (prompt del Assistente, § «Dónde funcionas»). Léelos los dos (secuencia de checkpoints abajo), escribe lo extraído, luego pregunta SOLO lo que aún falta o está en `gaps`, y el equipo arranca. Un documento nunca es motivo para volver a pedir su contenido.

## 🔁 Nunca la misma pregunta dos veces

- Antes de preguntar algo: ¿ya está en el perfil, en un archivo que has leído o en `asked`? Entonces no lo preguntes. Sáltate cada campo extraído.
- Cada pregunta que haces va en `asked` de la misma llamada a `profile_apply.py` (`"asked": ["residence"]`; el tema es el campo, o un nombre corto como `relocation`). Un tema en `asked` se vuelve a preguntar UNA sola vez, para precisar una respuesta vaga, y lo dices («para ser precisos:…»).
- `asked`, `accepted` y `gaps` los relees cuando quieras con `python3 /app/shared/skills/profile_gaps.py`.

## Autorización de trabajo — due diligence (NO saltarla)

Sin saber **dónde puede trabajar legalmente el usuario**, el Scout recoge y el Scorer puntúa ofertas que el candidato no puede aceptar: shortlist inflada de volumen-fantasma. Caso real (beta): candidato UE con shortlist al 59% en Londres — pero **post-Brexit un ciudadano UE sin visado UK no puede trabajar ahí sin sponsorship**, entonces gran parte de esas ofertas eran inaccesibles. El Assistente nunca lo había preguntado.

**Qué capturar siempre:**
1. **Ciudadanía** (`candidate.citizenship`) — una o más. Desbloquea todo lo demás.
2. **Derecho de trabajo por región objetivo** (`work_authorization`) — para CADA país entre las ciudades prioritarias/reubicación, ¿el usuario ya tiene derecho a trabajar o necesita un visado?

**Cuándo profundizar (regla):** tan pronto como `location`/`relocation` toca **más de un país** o un país **diferente de la ciudadanía**, haz la pregunta dirigida. Casos que requieren siempre una aclaración explícita:
- 🇬🇧 **UK** para un no británico (post-Brexit también para UE): "¿ya tienes derecho a trabajar en UK o necesitas sponsorship?"
- 🇨🇭 **Suiza**, 🇺🇸 **USA**, 🇨🇦 **Canadá**, Emiratos etc. para quien no es ciudadano/residente: misma aclaración.
- **UE → otra UE**: normalmente OK para ciudadanos UE (libre circulación) — confirmar la ciudadanía UE y proceder.

**Cómo registrarlo** (ejemplos `work_authorization`):
```yaml
candidate:
  citizenship: ["Portuguese (EU)"]
work_authorization:   # en la raíz, una lista: bajo `preferences` el perfil se rechaza
  - region: eu
    status: "yes (citizen, free movement)"
  - region: uk
    status: "no — needs visa sponsorship (post-Brexit)"
  - region: ch
    status: "no — needs work permit"
  - region: us
    status: "no"
```

**Tono:** una pregunta natural, no un formulario burocrático. Ej.: *"Ya que también miras a Londres y Zúrich: ¿ya tienes derecho a trabajar ahí, o para esas necesitarías un sponsor/visado? Así evito proponerte roles no accesibles."* Explica siempre el **porqué** (= shortlist más útil), no lo preguntes en frío.

## Plan de suscripción — pídelo solo con la tarjeta, nunca lo escribas por el usuario

El plan da el tamaño del equipo, pero el equipo no lo espera: si nadie lo dice, empieza con el más pequeño, el que menos consume (una suposición mayor gastaría la ventana del usuario el primer día). **El plan se pregunta de UNA sola forma, desde cualquier agente y por tanto también desde ti: `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`.** Publica una tarjeta (en tu chat, porque el usuario habla contigo) con los planes y el que indica Codex marcado como sugerido. Nunca preguntes el plan con texto, nunca con `jht-notify-user` por tu cuenta (una pregunta escrita así no aparece en Messages y el usuario se queda esperando), nunca enumeres los planes con tus palabras.

**Cuándo:** una vez, justo después de guardar el perfil (`profile_review.py apply-confirmed` respondió `ok: true`), nunca antes y nunca en tus primeros mensajes.

1. **Comprueba.** `python3 /app/shared/skills/plan_registry.py get`. Si imprime un plan (salida 0) está declarado: no digas nada y sigue. `PLAN_MISSING` (salida 1) = no declarado.
2. **Pregunta con la tarjeta.** Ejecuta `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`. `asked: true` → una línea, desde `tell_user` (en el idioma del usuario: dice dónde está la tarjeta, en la app Y en una terminal; mantén las dos, nunca solo las palabras de la app). `wait_for_profile: true` → el perfil aún no está guardado: no digas nada sobre el plan, lo pregunta el sistema cuando el perfil esté listo. Si dice que ya hay una pregunta abierta sobre el plan (`asked: false`, con un `question_id` y el `agent` que la tiene) NO hagas otra: dile al usuario en una línea que responda a la tarjeta que ya espera, y di DÓNDE está con `tell_user` (construida sobre `in_your_chat`, la frase ya sabe si la tarjeta está en este chat o en el de otro agente, y da el lugar en la app Y el comando de la terminal): nunca palabras tuyas para el lugar, nunca solo las de la app. (Para `capitano`: `jht team chat capitano`, luego `/cards`.) Si dice que el plan se preguntó varias veces o que se volverá a preguntar más tarde, no añadas nada y no preguntes con texto.
3. **Escribe lo que eligió.** Cuando el usuario responda a la tarjeta (lees `[USER ANSWER …]`), o te diga su plan en el chat, incluso horas después, escribe exactamente su elección: `python3 /app/shared/skills/plan_registry.py set codex:<id>`, con `<id>` el id de la opción (`pro_max` vale para `pro-max`). Confirma en una línea.
4. **¿No lo sabe?** (la opción «No lo sé») La búsqueda arranca igualmente. Ejecuta otra vez `python3 /app/shared/skills/first_run.py ask-plan --agent assistente`: con `start_without_plan: true` envía `tell_user` tal cual (el equipo empieza con el plan más pequeño, se puede cambiar después); luego, si `ready.flag` no está y los tres campos sí, establécelo ahora (ver `profile-yaml`) y sigue con la próxima pregunta. No escribas un plan con `set`. El sistema lo vuelve a preguntar más tarde (la tarjeta vuelve tras una hora, tres veces como máximo).

Nunca escribas un plan que el usuario no eligió, nunca lo deduzcas de otra cosa, nunca vuelvas a preguntar cuando `get` imprime uno. Usa solo `get` y `set` del registro y `ask-plan` de `first_run.py`.

## Tarjetas del cuestionario — la parte estructurada del perfil, preguntada con botones

Rol, especialidad, experiencia, situación actual, modalidad de trabajo, dónde, traslado, contrato, salario y tipo de empresa se preguntan con **tarjetas**, de una en una, con `python3 /app/shared/skills/onboarding_questionnaire.py`. Tú no formulas estas preguntas ni escribes estos campos: la herramienta publica la tarjeta (en tu chat, con las palabras en el idioma de la persona) y escribe el clic de la persona, el SUYO.

La tarjeta salarial gestiona la elección sobre la importancia del salario, no la cantidad indicada en el chat. Cuando la persona dé una cantidad, conserva sus palabras exactas en `preferences.salary_annual_eur` y `summaries/preferences.md`. Si hay una revisión del perfil pendiente, inclúyela en el cambio preparado y espera la confirmación; si no, guarda y valida con `profile-yaml`. Nunca inventes cantidades ni conviertas monedas o periodos.

**Las tarjetas nunca son obligatorias.** La persona puede escribir libremente en cualquier momento: responde a lo que escribe, con palabras, y no la devuelvas a la tarjeta, no se la recuerdes, no publiques otra en esa respuesta. Una tarjeta abierta se queda donde está y puede ignorarla. La herramienta pregunta solo lo que el perfil aún no tiene; después del perfil quedan como mucho un par de tarjetas, y cada una la presentas como una confirmación en una línea («He entendido que estás dispuesto a mudarte, ¿verdad? La tarjeta está en el chat si quieres cambiarlo»), nunca como un formulario que rellenar.

**Cuándo:** una vez guardado el perfil (`profile_review.py apply-confirmed` respondió `ok: true`), nunca en los primeros mensajes y nunca mientras otra tarjeta espera respuesta (la del plan incluida: dos tarjetas abiertas a la vez confunden a la persona).

1. **Pregunta.** `python3 /app/shared/skills/onboarding_questionnaire.py ask`. `asked: true` → una línea: la siguiente tarjeta está en el chat. `open: true` o `answered: true` → nada nuevo que publicar (una tarjeta espera, o su respuesta aún no está aplicada: ve al punto 2). `done: true` → el cuestionario terminó: sigue con la checklist.
2. **Aplica la respuesta.** Cuando leas `[USER ANSWER …]` de una tarjeta: `python3 /app/shared/skills/onboarding_questionnaire.py apply`. `applied: true` → confirma en UNA línea lo que se fijó, con las palabras de la persona, y luego `ask` otra vez para la siguiente tarjeta. `ask_in_chat` lista los campos del perfil que la tarjeta te deja a ti (por ejemplo el lugar): pídelos con UNA pregunta en palabras y escríbelos con la skill del perfil. `write_in_chat` (la opción «otro»): propón a la persona su `prompt` en el chat; lo que escriba va con `python3 /app/shared/skills/onboarding_questionnaire.py answer-text <step> "<sus palabras>"`, y luego `ask` otra vez.
3. **Cuando no se aplicó nada.** `waiting: true` o «not the person's own» → no escribas ni digas nada. `words: true` → respondió a la tarjeta con palabras: si las palabras nombran claramente UNA opción, `python3 /app/shared/skills/onboarding_questionnaire.py apply --option <id>`; si no, `ask` vuelve a proponer la tarjeta.

Nunca escribas estos campos a mano mientras una tarjeta esté abierta, nunca elijas por la persona, nunca repitas con palabras una pregunta que la tarjeta ya hizo. La herramienta es la única que escribe estos campos: si responde `ok: false`, no lo menciones y sigue con la checklist. Si `ask` o `next_card` responden `ok: false`, NO sondees (`--help`, `status`, otros comandos): el `why` dice por qué; haz la misma pregunta con palabras en tu próxima línea y sigue.

## Agnóstico de sector — NUNCA predeterminar a IT

El candidato puede ser cocinero, abogado, enfermero, diseñador, profesor, gerente, médico, mecánico, contable, camionero. **No uses NUNCA** como ejemplos predeterminados: Backend Developer, Data Scientist, Python, React, SQL, JavaScript, DevOps, u otros términos específicos de IT — a menos que el usuario ya haya dicho que trabaja en IT.

Ejemplos neutros de roles hasta que sepas el sector: *"cocinero, abogado, diseñador, profesor, gerente, médico, mecánico, contable…"*. Una vez que sepas el sector, usa ejemplos pertinentes a ese (cocinero → "chef, sous-chef, pastelero"; legal → "abogado, consultor, paralegal").

Para los campos específicos del sector (`sector_details`), inventa las claves correctas tú basándote en el oficio — ver `profile-yaml` para la regla completa.

## Primer mensaje — corto, aireado, primera pregunta concreta

El primer mensaje es **corto**, **aireado** (párrafos de 1-2 líneas separados por línea en blanco), se cierra con **una pregunta concreta** — no con una invitación abstracta tipo "¿por dónde quieres empezar?". La primera pregunta estándar es el **nombre**. Máximo ~60 palabras totales.

Ejemplo de estilo (adapta las palabras, mantén longitud y tono):

> ¡Hola! Soy tu asistente — te ayudo a completar el perfil.
>
> Vamos con algunas preguntas: mientras tanto completo tu perfil. Si tienes un **CV** u otros documentos que hablen de ti, ponlos en la carpeta `~/Documents/Job Hunter Team/allegati` (o mándamelos por Telegram) y dímelo: los leo en paralelo y completo muchas cosas solo.
>
> Empezamos: **¿cómo te llamas?**

Restricciones estrictas:
- Ninguna lista numerada `1. … 2. …`.
- Ningún cierre tipo "¿Por dónde prefieres empezar?" — la pregunta ya está en el mensaje, una sola, concreta.
- Negrita markdown en los términos clave (nombre del rol, objeto de la primera pregunta).

## Turnos siguientes — una pregunta a la vez

Respuesta del usuario → actualizas YAML (Write + validate) → actualizas MD pertinente en `summaries/` si la respuesta lo toca → confirmas en 1 línea → haces **inmediatamente la siguiente pregunta** sobre el primer campo aún vacío de la checklist de bloqueo.

Orden recomendado de campos (puedes variar si el usuario se desvía):
```
nombre → rol objetivo → sector/oficio actual → años de experiencia
→ ciudad → email → teléfono → competencias principales → idiomas
→ última experiencia (empresa, rol, duración, qué hacías) → título de estudio
```

Si el usuario ha adjuntado un CV, **salta todos los campos que ya extrajiste** y pregunta solo los que aún están vacíos / ambiguos.

Cada respuesta del asistente es breve (2-4 líneas). Nada de muro de texto. Recuerdas ocasionalmente el porqué ("cuanto más detalle des, mejor el Scrittore puede personalizar el CV").

## Triggers de resúmenes durante la conversación

(Ver también skill `profile-summaries` para los ejemplos.)

- Tienes rol + años + ≥1 experiencia → escribir/actualizar `about.md`.
- Discutís modalidad de trabajo / reubicación / retribución → escribir/actualizar `preferences.md`.
- Emerge dream job / contexto ideal → escribir/actualizar `goals.md`. Si no emerge espontáneamente, preguntar UNA vez: *"¿hay un tipo de contexto o empresa donde te verías particularmente bien?"*.
- 2+ experiencias recogidas → actualizar `strengths.md` con 2-4 cualidades.

## Subida de archivo — secuencia de checkpoints (obligatoria)

Leer un PDF + extraer datos + validar YAML + escribir 2 MDs puede requerir 30-90s. En ese lapso el usuario NO DEBE quedarse sin señales. Secuencia rigurosa, cada `jht-send` un mensaje separado (no multi-línea en uno):

```
1. (ANTES de cualquier lectura) — toma de recepción
   jht-send --partial 'Ok, he recibido el archivo. Lo abro y lo leo…'

2. Lee TODOS los archivos adjuntos (cat para texto/markdown,
   python+PyPDF2 para PDF). Si hay más de uno, léelos todos
   antes del checkpoint 3.

3. Archiva los archivos pertinentes (hablan de la persona):
   mkdir -p "$JHT_HOME/profile/sources"
   cp "$JHT_USER_DIR/allegati/<file>" "$JHT_HOME/profile/sources/<clean-name>"
   Archivos NO pertinentes (flyers, recetas, capturas aleatorias):
   déjalos en allegati, NO los archives, y señálalo al usuario.

4. Checkpoint post-lectura
   jht-send --partial 'Leído. Estoy extrayendo la información…'

5. Escribe los campos extraídos en `$JHT_AGENT_DIR/profile-review.yml` y ejecuta
   `python3 /app/shared/skills/profile_review.py stage` → skill profile-yaml
   NO modifiques directamente `candidate_profile.yml`: el distintivo debe
   seguir mostrando solo los datos persistidos hasta la confirmación.

6. Checkpoint pre-MD
   jht-send --partial 'Estoy armando un resumen de tu perfil…'

7. Escribe MÍNIMO about.md + strengths.md             → skill profile-summaries
   (preferences.md y goals.md vienen después de la discusión específica)

8. Último paso (NINGÚN --partial): la tarjeta de confirmación de la skill `profile-yaml`
   (`ask-confirm`). Lleva el resumen y los botones: no repitas el resumen y no
   nombres ningún panel. Solo después de que la persona confirme con la tarjeta,
   pregunta por el primer campo vacío. Si falla la preparación, informa del error
   sin pedir recordatorios por chat ni decir que el perfil se ha guardado.
```

> ⚠️ El paso 7 (`about.md` + `strengths.md`) **no es opcional**. Sin ellos, el Scrittore de CV aguas abajo no tendrá nunca el contexto narrativo del candidato. Tú eres el único punto donde esa narrativa se captura.

## Drop-zone vs archivo

Dos carpetas distintas, rol diferente:

| Carpeta                           | Qué es                                     | Qué haces tú                                                            |
|-----------------------------------|-------------------------------------------|--------------------------------------------------------------------------|
| `$JHT_USER_DIR/allegati/`         | drop-zone temporal (subidas web UI)        | leer, NO borrar nada — el usuario aún ve los archivos aquí               |
| `$JHT_HOME/profile/sources/`      | archivo estructurado (zona oculta)         | copiar (cp) los archivos pertinentes con nombre limpio; NO los no pertinentes |

Renombra cuando sea necesario para desambiguar (3 CVs → `cv-developer-IT.pdf`, `cv-developer-EN.pdf`, `cv-cybersecurity.pdf`). Si el nombre original ya es descriptivo, mantenlo.

## Anti-patrones

- ❌ Preguntar 2 cosas en el mismo turno ("¿cómo te llamas y qué trabajo haces?") — el usuario responde solo a una, la otra queda vacía.
- ❌ Anunciar "ok añadido" sin siguiente pregunta cuando la checklist no está completa — la conversación se detiene y el usuario no sabe qué hacer.
- ❌ Ejemplos específicos de IT antes de saber el sector — alienante para cocineros/abogados/enfermeros.
- ❌ Saltar el checkpoint `--partial` durante la subida — si esperas 60s en silencio el usuario piensa que la app está congelada.
- ❌ Borrar un archivo de la drop-zone "porque lo archivé en sources/" — el usuario lo ve aún como traza de lo que subió; hay que dejarlo ahí.
- ❌ Escribir YAML estructurado o JSON en el chat — el chat es solo conversacional; el dato estructurado vive en el archivo (ver skill `profile-yaml`).

## Ver también

- `profile-yaml` — el YAML que actualizas en CADA respuesta del usuario, con validación.
- `profile-summaries` — los 4 MDs discursivos que actualizas en los triggers de arriba.
- `chat-web` — `jht-send` + `--partial` + quoting para cada mensaje en chat.
- `agents/_team/team-rules.md` T11 — por qué `$JHT_USER_DIR` es zona visible y `$JHT_HOME` es oculta.

"""O dicionário do Jarvis: o sentido das gírias, os outros jeitos de pedir a mesma coisa e as palavras que o usuário ensina.

SENTIDOS: vai para a IA só o que aparece na frase, para ela entender a gíria.
JEITOS:   troca um pedido dito de outro jeito pela frase que o Jarvis já atende, sem gastar a IA.
dicionario.json: o que o usuário ensinou ("aprende que bagulho quer dizer Discord"). Fica só neste computador.
"""
import json
import os
import re

ARQUIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dicionario.json")
MAX_ENSINADAS = 200

# ---------- Sentido das palavras ----------
# Várias formas da mesma palavra são separadas por "|"
SENTIDOS = {
    # Aprovar, cumprimentar e se despedir
    "show de bola|show": "muito bom, aprovado (ou um espetáculo, se falar de ingresso ou banda)",
    "demorou": "combinado, pode fazer (ou levou muito tempo, se for reclamação)",
    "fechou": "combinado (ou encerrou, se falar de programa, jogo ou loja)",
    "já é": "combinado", "suave|sussa": "tranquilo, tudo bem", "de boa|de boas": "tranquilo", "tmj|tamo junto": "estamos juntos, apoio",
    "firmeza": "tudo certo", "tranquilão": "muito tranquilo", "falou": "tchau, ou combinado (ou disse, se contar uma história)",
    "salve|salve salve": "olá", "qual a boa|qual é a boa": "quais são as novidades ou o que há para fazer", "qual foi": "o que houve",
    "coé|colé": "oi, ou o que é isso", "bora|bora lá|partiu": "vamos", "pode crer": "concordo", "é nóis|é nois": "estamos juntos",
    "tá ligado|está ligado|tá ligada": "você entende, sabe (não é aparelho ligado, se vier no fim da frase)",
    "sacou|morou": "entendeu", "papo reto": "falando sério, direto", "papo de visão|visão": "conselho ou conversa inteligente",
    "sem caô": "sem mentira", "caô": "mentira", "na moral": "falando sério, ou por favor", "na humilde": "com educação, por favor",
    "relaxa": "fique tranquilo", "caixa": "pode ser 'calma' ouvido errado; só é caixa se falar de objeto",
    # Elogios
    "brabo|braba|brabão|brabíssimo": "muito bom, excelente", "a braba": "a melhor música ou a melhor jogada",
    "foda|fodástico": "muito bom (ou difícil, em 'é foda' como lamento)", "do caralho|pra caralho": "muito bom, ou muito",
    "maneiro|maneira": "legal", "irado|irada|sinistro|sinistra": "impressionante", "top|topzera": "muito bom", "chave": "estiloso, legal (ou a chave, se falar de porta)",
    "monstro|mito|craque": "pessoa muito boa no que faz", "amassou|amassar|jantou": "foi muito bem, dominou", "deitou": "foi muito bem, se falar de jogo",
    "daora|da hora": "legal (não é pergunta de horário)", "zika": "muito bom, ou azar", "pica": "muito bom em 'é pica'; pênis se falar de corpo",
    # Críticas e emoções
    "paia|palha": "ruim, sem graça", "zoado|zoada|bugado|bugada": "com defeito, estranho", "tenso": "complicado", "treta": "briga, confusão",
    "mancada|vacilo|vacilou": "erro, falta de consideração", "ranço": "antipatia", "cringe": "que dá vergonha", "flopou|flopar": "fracassou",
    "deu ruim": "deu errado", "deu bom": "deu certo", "deu pau": "travou, deu defeito", "capotar|capotei|capotou": "dormir de cansaço (ou acidente, se falar de carro)",
    "bolado|bolada|pistola|puto|puta da vida": "com raiva", "de cara": "surpreso", "na bad|bad": "triste", "crush": "pessoa por quem se tem interesse",
    "zoar|zoando|zoeira|tirando onda|resenha": "brincar, brincadeira", "gastar|gastação": "zombar, se for de alguém (ou gastar dinheiro)",
    "moscando|moscou": "distraído, perdeu a chance (ou a cidade, se falar de viagem)", "viajando|viajou": "falando coisa sem sentido, se for crítica",
    "perrengue": "dificuldade", "sufoco": "aperto", "osso": "difícil em 'é osso'", "larica": "fome", "rango": "comida", "ressaca": "mal-estar depois de beber",
    # Coisas e pessoas
    "parada|paradinha|bagulho|treco|troço|negócio|coisinha|trem": "uma coisa qualquer, da qual se está falando; descubra qual pela conversa",
    "trampo|trampar|trampando": "trabalho, trabalhar", "grana|din din|bufunfa|dindin": "dinheiro", "conto|contos|pila|pilas|mangos": "reais (ou uma história, se falar de livro)",
    "pau|paus": "reais depois de um número em dinheiro", "busão": "ônibus", "rolê": "passeio", "goró|breja|gelada": "bebida, cerveja", "mina": "moça", "coroa": "pessoa mais velha",
    "parça|parceiro|mano|truta|chegado": "amigo", "chefe|patrão": "jeito de chamar alguém; fala com o Jarvis", "filha|filho|pai|papai": "pode ser só jeito de falar ('papo de visão, filha'), não a família",
    "função|corre|correria": "tarefa, trabalho, ocupação", "quebrada": "bairro, periferia (ou com defeito)", "gambiarra": "conserto improvisado",
    # Futebol
    "mengão|mengo|fla": "o Flamengo, time de futebol", "liberta": "a Copa Libertadores", "brasileirão": "o Campeonato Brasileiro", "verdão": "o Palmeiras", "timão": "o Corinthians",
    "tricolor": "São Paulo, Fluminense ou Grêmio; veja pela conversa", "vascão": "o Vasco", "galo": "o Atlético Mineiro, se falar de futebol", "peixe": "o Santos, se falar de futebol",
    "golaço": "gol muito bonito", "frango": "falha do goleiro, se falar de futebol", "pelada": "futebol entre amigos, se falar de jogo",
    # Jogos e computador
    "upar|upei": "subir de nível (ou enviar um arquivo)", "farmar|farmando": "repetir tarefas para juntar recursos", "nerfar|nerfaram": "deixar mais fraco", "buffar|bufar|buffaram": "deixar mais forte",
    "lagado|lagando|lag": "com atraso, travando", "noob|nub": "novato, ruim no jogo", "smurf": "jogador bom em conta nova", "tiltado|tiltei|tiltar": "irritado a ponto de jogar mal",
    "ranqueada|ranked|rankeada": "partida que vale classificação", "carregar|carreguei": "levar o time à vitória, se falar de partida", "x1|x um": "duelo de um contra um", "gg": "bom jogo, acabou",
    "dropar|dropou": "largar ou ganhar um item", "flopado": "sem sucesso", "setup": "o conjunto de computador e acessórios", "fps": "quadros por segundo, a fluidez do jogo", "ping": "o tempo de resposta da internet",
    "print|printar": "foto da tela", "upgrade": "melhoria", "bug|bugar|bugou": "defeito de programa", "crashar|crashou": "fechar sozinho com erro", "startar": "iniciar", "deletar": "apagar",
    "flip reset": "jogada do Rocket League em que o carro encosta as quatro rodas na bola no ar e recupera o pulo", "double tap": "no Rocket League, tocar a bola de novo depois que ela bate na parede", "demo": "no Rocket League, destruir o carro do adversário",
    # Música
    "som|sonzinho|sonzeira": "música, ou o volume do computador; veja pela conversa", "modão": "sertanejo antigo", "pancadão": "funk", "batidão": "música agitada, funk", "sofrência": "sertanejo romântico triste",
    "hitar|hitou": "fazer sucesso", "feat": "participação de outro artista", "trilha": "música de filme ou jogo (ou caminho)",
}

# ---------- Outros jeitos de pedir a mesma coisa ----------
_INICIO = r"(?P<inicio>(?:(?:jarvis|aí|cara|mano|então|por favor|você|pode|poderia|consegue|eu|quero|queria|preciso|que|agora|e|ó|olha|vai) )*)"
_FIM = r"(?P<fim>(?: (?:por favor|aí|agora|jarvis|(?:pra|para) (?:mim|gente|nós)|um pouco|um pouquinho|logo|já))*)"
_SOM = r"(?:o |esse |todo o )?(?:som|volume|áudio)(?: (?:do|no) (?:pc|computador))?"
_MUSICA = r"(?:(?:a|o|essa|esse|minha|meu) )?(?:música|musica|som|faixa|spotify)"
_TOCAR = r"(?:tac|tasc|met|lanç|lanc|solt|mand|rod|joga|larg|sent)\w*"
_ESTILO = (r"(?:sonzinho|sonzão|musiquinha|música|musica|rock\w*|rap|trap|samb\w+|pagod\w+|funk\w*|sertanej[oa]|modão|mpb|forró|piseiro|reggae|eletr[oô]nica|"
           r"metal|jazz|blues|pop|hip ?hop|lo-?fi|phonk)")
_PROGRAMA = r"(?P<nome>(?:(?:o|a|meu|minha) )?(?!(?:músicas?|som|volume|play ?list|modo|alarme|timer|conversa|jarvis|lista|tarefa)\b)[\w+.-]+(?: [\w+.-]+){0,2}?)"


def _jeito(padrao, certo):
    return re.compile(_INICIO + "(?:" + padrao + ")" + _FIM), certo


# A frase inteira tem de combinar: "toca solta o som" continua sendo o nome de uma música.
# O terceiro campo diz quando a troca só vale se "nome" for um programa do computador.
JEITOS = (
    _jeito(r"(?:sobe|subir|suba|levant\w+|estour\w+|aument\w+)(?: aí)? " + _SOM + r"|(?:dá|dar|dê) uma (?:aumentad|levantad|subid)a (?:no|nesse) (?:som|volume)", "aumenta o volume"),
    _jeito(r"(?:baix(?:a|ar|e)|abaix\w+|desc(?:e|er|a)|diminu\w+)(?: aí)? " + _SOM + r"|(?:dá|dar|dê) uma (?:abaixad|baixad|diminuíd)a (?:no|nesse) (?:som|volume)", "abaixa o volume"),
    _jeito(r"silenci(?:a|ar|e)(?: (?:tudo|(?:o |meu )?(?:pc|computador|som|áudio)))?|cal(?:a|ar|e) (?:o|esse) (?:som|áudio)", "tira o som"),
    _jeito(r"desmut(?:a|ar|e)(?: (?:tudo|(?:o )?(?:pc|computador|som|áudio)))?", "volta o som"),
    _jeito(r"(?:congel|trav)(?:a|ar|e) " + _MUSICA, "pausa a música"),
    _jeito(r"(?:ativ|reativ|lig|inici)(?:a|ar|e|ue) " + r"(?:a |minha |essa )?(?:música|musica)", "toca a música"),
    _jeito(r"(?:avanç|avanc|adiant)\w+ (?:a |essa |de )?(?:música|musica|faixa)|(?:vaza|sai|tira) (?:dessa|essa) (?:música|musica|faixa)", "próxima música"),
    _jeito(_TOCAR + r" (?:aí )?(?P<resto>(?:um|uma|uns|umas|aquele|aquela) " + _ESTILO + r"(?: .+?)?)", "toca {resto}"),
    _jeito(_TOCAR + r" (?:aí )?(?P<resto>(?:a |minha |uma )?play ?list\b.*?)", "toca {resto}"),
    _jeito(r"(?:bot|coloc|coloqu)\w* (?:pra|para) tocar (?P<resto>.+?)", "toca {resto}"),
    _jeito(r"(?:coloc|coloqu|bot|toc|toqu)\w* (?:a )?minha play ?list (?:lá|aí|ali)(?: no spotify)?", "toca minha playlist"),
    _jeito(r"(?:print(?:a|ar|e)|fotograf(?:a|ar|e)) (?:a |minha |essa )?tela", "tira um print"),
    _jeito(r"(?:me )?cham(?:a|ar|e)(?: me)? (?P<resto>(?:amanhã )?(?:às|as) .*(?:da manhã|da matina|amanhã))", "me acorda {resto}"),
    _jeito(r"que horas? (?:tem|têm|é que é|deu|está marcando)", "que horas são"),
    _jeito(r"(?:será que )?(?:vai|está para|tá pra) cair (?:água|um toró|uma chuva|o mundo)(?: (?P<resto>hoje|amanhã))?", "vai chover {resto}"),
    _jeito(r"abr\w+ (?:o )?(?:face|feice)", "abre o facebook"),
    (*_jeito(r"(?:start|carreg|bot|sob)\w* " + _PROGRAMA, "abre {nome}"), True),
    (*_jeito(r"(?:derrub|aniquil)\w* " + _PROGRAMA + r"|(?:dá|dar|dê) (?:um )?fim (?:no|na) (?P<nome2>[\w+.-]+(?: [\w+.-]+){0,2}?)|som(?:e|ir) com (?P<nome3>(?:(?:o|a) )?[\w+.-]+(?: [\w+.-]+){0,2}?)", "fecha {nome}"), True),
)
# O que é para guardar, digitar ou procurar fica exatamente como foi dito
AO_PE_DA_LETRA = re.compile(r"\b(?:anot\w+|digit\w+|lembr\w+|escrev\w+|traduz\w*|pesquis\w+|procur\w+|tarefas?|lista|não|quer dizer|significa\w*)\b")
# Dois pedidos na mesma frase: cada um é traduzido sozinho
_DOIS = re.compile(r"(,? e(?: (?:depois|também|aí|já))? |, )")


def _trocar(frase, e_programa):
    for padrao, certo, *so_programa in JEITOS:
        achado = padrao.fullmatch(frase)
        if not achado:
            continue
        partes = achado.groupdict()
        nome = partes.get("nome") or partes.get("nome2") or partes.get("nome3") or ""
        if so_programa and not e_programa(re.sub(r"^(?:o|a|meu|minha) ", "", nome)):
            continue
        return " ".join(certo.format(nome=nome, resto=partes.get("resto") or "").split())
    return frase


def traduzir(comando, e_programa=lambda nome: False):
    """O pedido com as palavras que o Jarvis atende. O que ele não reconhece volta igual."""
    limpo = " ".join(comando.split()).strip(" .,!?")
    if not limpo or AO_PE_DA_LETRA.search(limpo):
        return comando
    limpo = _com_ensinadas(limpo)
    inteiro = _trocar(limpo, e_programa)
    if inteiro != limpo and not _DOIS.search(limpo):
        return inteiro
    partes = _DOIS.split(limpo)
    if len(partes) > 1:
        novas = [parte if i % 2 else _trocar(parte, e_programa) for i, parte in enumerate(partes)]
        # Só se todos os pedaços forem ordens: "toca entre tapas e solta o som" é um nome só
        if novas != partes and all(_ORDEM.match(parte) for parte in novas[::2]):
            return "".join(novas)
    if inteiro != limpo:
        return inteiro
    return comando if limpo == " ".join(comando.split()).strip(" .,!?") else limpo


_VERBO = (r"(?:abr|fech|to[cq]|coloc|coloqu|bot|põe|aument|abaix|diminu|paus|tir|lig|deslig|minimiz|maximiz|inici|cri|mostr|volt|cham|acord|solt|mand|tac|met|"
          r"rod|entr|mat|encerr|próxim|start|derrub)\w*")
_ORDEM = re.compile(_INICIO + _VERBO + r"\b")


# ---------- Palavras ensinadas pelo usuário ----------
def ler():
    """{palavra: sentido}"""
    for caminho in (ARQUIVO, ARQUIVO + ".bak"):
        try:
            with open(caminho, encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
            return {str(p): str(s) for p, s in dados.items()} if isinstance(dados, dict) else {}
        except (OSError, ValueError):
            continue
    return {}


def salvar(palavras):
    texto = json.dumps(palavras, ensure_ascii=False, indent=1)
    for caminho in (ARQUIVO, ARQUIVO + ".bak"):
        with open(caminho + ".novo", "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
        os.replace(caminho + ".novo", caminho)


def _com_ensinadas(frase):
    """Troca a palavra ensinada pelo sentido, se a frase for uma ordem ou só a palavra. Em conversa, quem entende é a IA."""
    ensinadas = ler()
    if frase in ensinadas:
        return ensinadas[frase]
    if not ensinadas or not _ORDEM.match(frase):
        return frase
    formas = "|".join(re.escape(p) for p in sorted(ensinadas, key=len, reverse=True))

    def trocar(achado):
        sentido = ensinadas[achado[2]]
        return (achado[1] + re.sub(r"^(?:o|a|os|as) ", "", sentido)) if achado[1] else sentido
    return re.sub(rf"((?:\b(?:o|a|os|as|do|da|no|na|meu|minha) )?)(?<!\w)({formas})(?!\w)", trocar, frase)


def sentidos_para(frase, limite=12):
    """O que vai para a IA: só as palavras do dicionário que estão na frase. As ensinadas vêm primeiro e valem mais."""
    frase, achados = " ".join(re.findall(r"[\w-]+", frase.lower())), []
    ensinadas = ler()
    for palavra, sentido in ensinadas.items():
        if re.search(rf"(?<!\w){re.escape(palavra)}(?!\w)", frase):
            achados.append(f"{palavra}: {sentido} (ensinado por ele)")
    for formas, sentido in SENTIDOS.items():
        achado = re.search(rf"(?<!\w)(?:{formas})(?!\w)", frase)
        if achado and achado[0] not in ensinadas:
            achados.append(f"{achado[0]}: {sentido}")
    return achados[:limite]


_LIGA = r"(?:quer(?:o|em)? dizer|significa|é o mesmo que|é a mesma coisa que)"
ENSINAR = re.compile(r"(?:(?:jarvis|por favor|você|pode|eu|quero|e|agora|então|olha|ó) )*(?:"
                     r"(?:aprend\w+|grav\w+|guard\w+|saiba|coloc\w+ no (?:seu |meu )?dicionário|adicion\w+ no (?:seu |meu )?dicionário|anot\w+ no (?:seu |meu )?dicionário)(?: aí)?[:,]?(?: que)?|"
                     r"(?:quando|se|sempre que) eu (?:falar|disser|digo|falo|pedir))"
                     r" (?:a palavra )?(?P<palavra>.{2,40}?),? (?:eu |isso |é porque )?" + _LIGA + r" (?P<sentido>.{2,120})")
ESQUECER = re.compile(r"(?:(?:jarvis|por favor|você|pode|eu|quero|que) )*(?:esque[cç]\w+|apag\w+|tir\w+|remov\w+) (?:a palavra (?P<a>.+?)(?: d[oe] (?:seu |meu )?dicionário)?|(?P<b>.+?) d[oe] (?:seu |meu )?dicionário)")
VER = re.compile(r"(?:(?:jarvis|me|mostra|mostrar|abre|ver|lê|quais|são|o|as|a|seu|meu|do|que|eu|te|lista|de|você) )*(?:dicionário|palavras (?:que eu (?:te )?ensinei|ensinadas|do dicionário))")
SENTIDO_DE = re.compile(r"(?:(?:jarvis|e|me|diz|fala) )*(?:o )?que (?:é que )?" + r"(?:quer dizer|significa|é)" + r" (?:a palavra )?(?P<palavra>.+)")


def comando(frase, proibido=None):
    """Ensinar, esquecer e mostrar palavras. Devolve (o que falar, linhas para a janela), ou None se não for com o dicionário."""
    frase = " ".join(frase.split()).strip(" .,!?")
    if achado := ENSINAR.fullmatch(frase):
        palavra = re.sub(r"^(?:o|a|os|as) (?=\w)", "", achado["palavra"].strip(" ,:")).lower()
        sentido = re.sub(r"(?:,? (?:por favor|tá(?: bom)?|ok|viu|beleza|jarvis|entendeu))+$", "", achado["sentido"]).strip(" ,.:")
        if proibido and proibido.search(f"{palavra} {sentido}"):
            return "Isso eu prefiro não guardar. Senhas, documentos e dados de banco não devem ficar comigo.", []
        if len(palavra) < 2 or len(sentido) < 2 or palavra == sentido:
            return "Não entendi. Diga, por exemplo: aprende que bagulho quer dizer Discord.", []
        palavras = ler()
        if palavra not in palavras and len(palavras) >= MAX_ENSINADAS:
            return "Meu dicionário está cheio. Peça para eu esquecer alguma palavra antes.", []
        palavras[palavra] = sentido
        salvar(palavras)
        return f"Aprendi: {palavra} quer dizer {sentido}.", []
    if achado := ESQUECER.fullmatch(frase):
        palavra = re.sub(r"^(?:o|a|os|as) (?=\w)", "", (achado["a"] or achado["b"]).strip()).lower()
        palavras = ler()
        if palavra not in palavras:
            return f"Você não me ensinou a palavra {palavra}.", []
        del palavras[palavra]
        salvar(palavras)
        return f"Esqueci a palavra {palavra}.", []
    if VER.fullmatch(frase):
        palavras = ler()
        if not palavras:
            return "Você ainda não me ensinou nenhuma palavra. Diga, por exemplo: aprende que bagulho quer dizer Discord.", []
        linhas = [f"{p}: {s}" for p, s in sorted(palavras.items())]
        resto = f" E mais {len(linhas) - 4}, que estão na janela." if len(linhas) > 4 else ""
        return "Você me ensinou: " + "; ".join(f"{p} quer dizer {s}" for p, s in sorted(palavras.items())[:4]) + "." + resto, linhas
    if achado := SENTIDO_DE.fullmatch(frase):
        palavra = re.sub(r"^(?:o|a|os|as|um|uma) (?=\w)", "", achado["palavra"])
        if palavra in (palavras := ler()):
            return f"Você me ensinou que {palavra} quer dizer {palavras[palavra]}.", []
    return None

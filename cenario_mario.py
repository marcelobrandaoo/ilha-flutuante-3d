import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

NOMES_COLECOES = (
    "Cenario_Base", "Plataformas", "Pontes", "Decoracao",
    "Personagens", "Moedas", "Iluminacao", "Camera",
)

ALTURA_TERRACO = 1.40
ALTURA_MIRANTE = 3.45
ALTURA_TORRE = 3.90
TERRACOS = (
    ("Terraço leste", 3, -1.5, ALTURA_TERRACO, 4, 5),
    ("Mirante leste", 3.5, 2.5, ALTURA_MIRANTE, 3, 3),
    ("Torre oeste", -3.5, 2.5, ALTURA_TORRE, 3, 3),
    ("Patamar baixo", -3, -1, 0.85, 2, 2),
)


def limpar_cena():
    # O script trabalha em uma cena própria e preserva as demais cenas.
    cena = bpy.data.scenes.get("Ilha Flutuante")
    if cena is None:
        cena = bpy.data.scenes.new("Ilha Flutuante")
    bpy.context.window.scene = cena
    for colecao in list(cena.collection.children):
        if colecao.get("gerada_pelo_script"):
            for objeto in list(colecao.objects):
                bpy.data.objects.remove(objeto, do_unlink=True)
            bpy.data.collections.remove(colecao)
    return cena


def criar_colecoes(cena):
    colecoes = {}
    for nome in NOMES_COLECOES:
        colecao = bpy.data.collections.new(nome)
        colecao["gerada_pelo_script"] = True
        cena.collection.children.link(colecao)
        colecoes[nome] = colecao
    return colecoes


def criar_material(nome, cor, metal=0):
    material = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    material.diffuse_color = (*cor, 1)
    material.use_nodes = True
    material.node_tree.nodes.clear()
    shader = material.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = (*cor, 1)
    shader.inputs["Roughness"].default_value = 0.38 if metal else 0.77
    shader.inputs["Metallic"].default_value = metal
    saida = material.node_tree.nodes.new("ShaderNodeOutputMaterial")
    saida.location.x = 300
    material.node_tree.links.new(shader.outputs["BSDF"], saida.inputs["Surface"])
    return material


def aplicar_textura(material, nome, madeira=False):
    # Cria uma imagem pequena e incorpora seus pixels ao arquivo Blender.
    tamanho = 64
    imagem = bpy.data.images.get(nome)
    if imagem is None:
        imagem = bpy.data.images.new(nome, width=tamanho, height=tamanho)
        imagem.colorspace_settings.name = "Non-Color"
        cor = material.diffuse_color
        sorteio = random.Random(19)
        pixels = []
        for y in range(tamanho):
            for x in range(tamanho):
                fator = sorteio.uniform(0.88, 1.12)
                if madeira:
                    fator *= 0.95 + 0.15 * math.sin(y * 0.85 + math.sin(x * 0.16))
                pixels.extend([canal * fator for canal in cor[:3]] + [1])
        imagem.pixels.foreach_set(pixels)
        imagem.update()
        imagem.pack()

    arvore = material.node_tree
    coordenadas = arvore.nodes.new("ShaderNodeTexCoord")
    coordenadas.location.x = -520
    textura = arvore.nodes.new("ShaderNodeTexImage")
    textura.location.x = -280
    textura.image = imagem
    shader = next(no for no in arvore.nodes if no.type == "BSDF_PRINCIPLED")
    arvore.links.new(coordenadas.outputs["UV"], textura.inputs["Vector"])
    arvore.links.new(textura.outputs["Color"], shader.inputs["Base Color"])


def organizar(objeto, nome, colecao, material=None):
    objeto.name = nome
    colecao.objects.link(objeto)
    for anterior in list(objeto.users_collection):
        if anterior != colecao:
            anterior.objects.unlink(objeto)
    if material is not None:
        objeto.data.materials.append(material)
    return objeto


def cubo(nome, posicao, dimensoes, colecao, material, borda=0.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=posicao)
    objeto = bpy.context.object
    objeto.scale = dimensoes
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if borda:
        chanfro = objeto.modifiers.new("Cantos suaves", "BEVEL")
        chanfro.width = borda
        chanfro.segments = 2
        objeto.modifiers.new("Normais", "WEIGHTED_NORMAL")
    return organizar(objeto, nome, colecao, material)


def esfera(nome, posicao, escala, colecao, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=posicao)
    objeto = bpy.context.object
    objeto.scale = escala
    for face in objeto.data.polygons:
        face.use_smooth = True
    return organizar(objeto, nome, colecao, material)


def cone(nome, posicao, raio, altura, colecao, material, raio_topo=0):
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=raio, radius2=raio_topo, depth=altura, location=posicao,
    )
    return organizar(bpy.context.object, nome, colecao, material)


def criar_base(colecao, materiais):
    cubo("Rodapé de pedra", (0, 0, -3.72), (10.28, 8.28, 0.38),
         colecao, materiais["pedra"], borda=0.10)
    cubo("Contorno escuro da base", (0, 0, -3.42), (10.12, 8.12, 0.32),
         colecao, materiais["terra_escura"], borda=0.04)
    criar_estratos("Ilha", 0, 0, 10, 8, -3.30, -0.27, colecao, materiais)


def criar_estratos(nome, x, y, largura, profundidade, base, topo, colecao, materiais):
    camadas = max(1, round((topo - base) / 0.39))
    espessura = (topo - base) / camadas
    cores = ("terra_escura", "terra", "terra_clara", "terra", "terra_escura")
    for camada in range(camadas):
        altura = base + (camada + 0.5) * espessura
        cubo(f"{nome} - Estrato {camada + 1}", (x, y, altura),
             (largura, profundidade, espessura), colecao,
             materiais[cores[camada % len(cores)]], borda=0.012)


def criar_gramado(nome, x, y, topo, colunas, linhas, colecao, materiais, coberturas=()):
    tons = ("grama", "grama_clara", "grama", "grama_escura", "grama_clara")
    for coluna in range(colunas):
        for linha in range(linhas):
            px = x + coluna - (colunas - 1) / 2
            py = y + linha - (linhas - 1) / 2
            if any(abs(px - cx) < largura / 2 and abs(py - cy) < profundidade / 2
                   for _, cx, cy, _, largura, profundidade in coberturas):
                continue
            cor = tons[(2 * coluna + 3 * linha) % len(tons)]
            cubo(nome, (px, py, topo - 0.14), (1.002, 1.002, 0.29),
                 colecao, materiais[cor], borda=0.024)


def criar_terraco(nome, x, y, topo, largura, profundidade, colecao, materiais):
    criar_estratos(nome, x, y, largura, profundidade, -0.27, topo - 0.27, colecao, materiais)
    criar_gramado(nome + " - Grama", x, y, topo, largura, profundidade, colecao, materiais)


def criar_rampa(nome, x, inicio_y, fim_y, inicio_z, fim_z, largura, colecao, materiais):
    meio_y = (inicio_y + fim_y) / 2
    percurso = fim_y - inicio_y
    subida = fim_z - inicio_z
    # Inclina o topo do cubo para apoiar a rampa sobre o terreno.
    corpo = cubo(nome + " - Terra", (x, meio_y, inicio_z),
                 (largura, percurso, 1), colecao, materiais["terra"], borda=0)
    for vertice in corpo.data.vertices:
        if vertice.co.z > 0:
            progresso = (vertice.co.y + percurso / 2) / percurso
            vertice.co.z = progresso * subida - 0.21
        else:
            vertice.co.z = -0.30

    angulo = math.atan2(subida, percurso)
    comprimento = math.hypot(percurso, subida)
    altura = (inicio_z + fim_z) / 2 - 0.105 * math.cos(angulo)
    centro_y = meio_y + 0.105 * math.sin(angulo)
    piso = cubo(nome + " - Grama", (x, centro_y, altura), (largura, comprimento, 0.21),
                colecao, materiais["grama"], borda=0.025)
    piso.rotation_euler.x = angulo


def criar_rampa_e_ponte(plataformas, pontes, materiais):
    for nome, x, y, topo, largura, profundidade in TERRACOS:
        criar_terraco(nome, x, y, topo, largura, profundidade, plataformas, materiais)
    criar_rampa("Acesso ao patamar", -3, -3.55, -2, 0, 0.85, 1.3, plataformas, materiais)
    criar_rampa("Subida do mirante", 4.16, -2.0, 1.0, ALTURA_TERRACO, ALTURA_MIRANTE,
                1.55, plataformas, materiais)
    criar_rampa("Acesso ao terraço", 0.30, -2.75, 0.65, 0, ALTURA_TERRACO,
                1.40, plataformas, materiais)

    # A ponte liga os dois topos em diagonal e desce em direção ao mirante.
    inicio = Vector((-2.24, 2.35, ALTURA_TORRE - 0.09))
    fim = Vector((2.20, 2.65, ALTURA_MIRANTE - 0.09))
    direcao = fim - inicio
    rotacao = direcao.to_track_quat("X", "Z")
    for indice in range(14):
        centro = inicio.lerp(fim, (indice + 0.5) / 14)
        tabua = cubo("Tábua da ponte", centro, (direcao.length / 14 - 0.012, 1.08, 0.16),
                     pontes, materiais["madeira"], borda=0.025)
        tabua.rotation_euler = rotacao.to_euler()
    for lateral in (-0.36, 0.36):
        centro = inicio.lerp(fim, 0.5) + rotacao @ Vector((0, lateral, -0.15))
        viga = cubo("Viga da ponte", centro, (direcao.length, 0.15, 0.16),
                    pontes, materiais["terra_escura"], borda=0.025)
        viga.rotation_euler = rotacao.to_euler()


def criar_decoracao(colecao, materiais):
    flores = ((-4.55, -3.2, 0), (-1.8, -3.55, 0), (0.2, -3.6, 0),
              (-3.6, -0.4, 0.85), (4.5, -3.5, ALTURA_TERRACO),
              (4.46, 3.2, ALTURA_MIRANTE), (-4.35, 2.75, ALTURA_TORRE))
    for x, y, z in flores:
        caule = cone("Caule", (x, y, z + 0.10), 0.045, 0.20, colecao, materiais["folha"], 0.023)
        caule.rotation_euler.y = 0.09
        esfera("Flor branca", (x + 0.009, y, z + 0.20), (0.115, 0.10, 0.095),
               colecao, materiais["olho"])
        for lado in (-1, 1):
            folha = esfera("Folha", (x + lado * 0.09, y, z + 0.035), (0.12, 0.058, 0.032),
                           colecao, materiais["folha"])
            folha.rotation_euler.z = lado * 0.45
    for x, y, z in ((-4.35, -2.55, 0), (0.7, -3.3, 0), (0.75, 2.65, 0),
                    (1.48, -2.7, ALTURA_TERRACO), (2.65, 3.35, ALTURA_MIRANTE),
                    (-3.5, 3.5, ALTURA_TORRE)):
        for deslocamento in (-0.11, 0, 0.11):
            folha = cone("Broto", (x + deslocamento, y, z + 0.10), 0.065, 0.20,
                         colecao, materiais["broto"])
            folha.rotation_euler.y = 3 * deslocamento


def criar_moeda(x, y, z, colecao, materiais):
    # O corpo fica em pé. A rotação em Z do pai gira todo o conjunto.
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, y, z))
    moeda = organizar(bpy.context.object, "Moeda", colecao)
    moeda.empty_display_size = 0.18
    for nome, raio, espessura, material in (
        ("Borda dourada", 0.30, 0.12, materiais["ouro"]),
        ("Face clara", 0.245, 0.145, materiais["ouro_claro"]),
    ):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=32, radius=raio, depth=espessura, rotation=(math.pi / 2, 0, 0),
        )
        disco = organizar(bpy.context.object, nome, colecao, material)
        disco.parent = moeda
        disco.location = (0, 0, 0)
    for lado in (-1, 1):
        marca = cubo("Marca da moeda", (0, 0, 0), (0.075, 0.035, 0.24),
                     colecao, materiais["ouro"], borda=0.025)
        marca.parent = moeda
        marca.location.y = lado * 0.071
    return moeda


def criar_personagem(nome, x, y, z, colecao, materiais, cor):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, y, z))
    corpo = organizar(bpy.context.object, nome, colecao)
    corpo.empty_display_size = 0.12
    corpo.rotation_euler.z = 0.33
    corpo.scale = (0.56, 0.56, 0.56)
    pecas = []
    pecas.append(esfera("Corpo", (0, 0, 0.43), (0.48, 0.37, 0.37), colecao, materiais[cor]))
    for lado in (-1, 1):
        dx = lado * 0.19
        pecas.append(esfera("Olho", (dx, -0.32, 0.48), (0.115, 0.075, 0.14), colecao, materiais["olho"]))
        pecas.append(esfera("Pupila", (dx, -0.382, 0.465), (0.052, 0.035, 0.074), colecao, materiais["escuro"]))
        pecas.append(esfera("Pé", (dx, -0.08, 0.12), (0.18, 0.20, 0.12), colecao, materiais["escuro"]))
        orelha = cone("Chifre", (dx, 0, 0.79), 0.11, 0.24, colecao, materiais["olho"])
        orelha.rotation_euler.y = lado * 0.24
        pecas.append(orelha)
    for peca in pecas:
        peca.parent = corpo


def apontar(objeto, alvo):
    direcao = Vector(alvo) - objeto.location
    objeto.rotation_euler = direcao.to_track_quat("-Z", "Y").to_euler()


def configurar_camera(cena, colecao):
    bpy.ops.object.camera_add(location=(13, -18, 10.4))
    camera = organizar(bpy.context.object, "Câmera ortográfica", colecao)
    apontar(camera, (0, 0, -0.02))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 23.0
    cena.camera = camera


def criar_ceu(cena, colecao):
    nome = "Textura incorporada - céu"
    imagem = bpy.data.images.get(nome)
    if imagem is None:
        largura, altura = 480, 270
        imagem = bpy.data.images.new(nome, width=largura, height=altura)
        imagem.colorspace_settings.name = "Non-Color"
        nuvens = (
            (0.03, 0.83, 0.12, 0.15), (0.14, 0.91, 0.10, 0.13),
            (0.34, 0.91, 0.15, 0.10), (0.43, 1.02, 0.12, 0.18),
            (0.65, 0.89, 0.10, 0.10), (0.78, 0.98, 0.16, 0.15),
            (0.89, 0.85, 0.11, 0.13), (1.02, 0.62, 0.13, 0.11),
            (0.03, 0.38, 0.12, 0.10), (0.12, 0.20, 0.14, 0.10),
            (0.92, 0.22, 0.14, 0.09), (1.03, 0.33, 0.12, 0.11),
        )
        pixels = []
        for linha in range(altura):
            v = linha / (altura - 1)
            for coluna in range(largura):
                u = coluna / (largura - 1)
                densidade = sum(math.exp(-2 * (((u - x) / rx) ** 2 + ((v - y) / ry) ** 2))
                                for x, y, rx, ry in nuvens)
                ondulacao = 0.10 * math.sin(65 * u + 4 * math.sin(27 * v))
                ondulacao += 0.06 * math.sin(126 * u - 92 * v)
                branco = max(0, min(1, (densidade + ondulacao - 0.31) * 1.26))
                azul = (0.42 - 0.27 * v, 0.66 - 0.25 * v, 0.91)
                pixels.extend(cor + (nuvem - cor) * branco
                              for cor, nuvem in zip(azul, (0.93, 0.96, 1)))
                pixels.append(1)
        imagem.pixels.foreach_set(pixels)
        imagem.update()
        imagem.pack()

    material = criar_material("Fundo de céu", (0.33, 0.58, 0.89))
    arvore = material.node_tree
    textura = arvore.nodes.new("ShaderNodeTexImage")
    textura.image = imagem
    coordenadas = arvore.nodes.new("ShaderNodeTexCoord")
    emissao = arvore.nodes.new("ShaderNodeEmission")
    arvore.links.new(coordenadas.outputs["UV"], textura.inputs["Vector"])
    arvore.links.new(textura.outputs["Color"], emissao.inputs["Color"])
    saida = next(no for no in arvore.nodes if no.type == "OUTPUT_MATERIAL")
    arvore.links.new(emissao.outputs["Emission"], saida.inputs["Surface"])

    camera = cena.camera
    rotacao = camera.rotation_euler.to_matrix()
    posicao = camera.location + rotacao @ Vector((0, 0, -55))
    bpy.ops.mesh.primitive_plane_add(size=1, location=posicao, rotation=camera.rotation_euler)
    fundo = organizar(bpy.context.object, "Céu com nuvens", colecao, material)
    escala = camera.data.ortho_scale * 1.002
    fundo.scale = (escala, escala * cena.render.resolution_y / cena.render.resolution_x, 1)
    fundo.visible_shadow = False
    fundo.visible_diffuse = False
    fundo.visible_glossy = False
    fundo.hide_set(True)


def configurar_luzes(cena, colecao):
    mundo = bpy.data.worlds.get("Ambiente da ilha") or bpy.data.worlds.new("Ambiente da ilha")
    mundo.use_nodes = True
    fundo = next(no for no in mundo.node_tree.nodes if no.type == "BACKGROUND")
    fundo.inputs["Color"].default_value = (0.46, 0.65, 0.86, 1)
    fundo.inputs["Strength"].default_value = 0.48
    cena.world = mundo

    bpy.ops.object.light_add(type="SUN", location=(-5, -5, 10))
    sol = organizar(bpy.context.object, "Sol", colecao)
    apontar(sol, (0, 0, 0))
    sol.data.energy = 2.55
    sol.data.angle = math.radians(12)

    bpy.ops.object.light_add(type="AREA", location=(4, -3, 6))
    area = organizar(bpy.context.object, "Preenchimento", colecao)
    apontar(area, (0, 0, 0))
    area.data.energy = 630
    area.data.size = 7


def criar_cenario():
    cena = limpar_cena()
    c = criar_colecoes(cena)
    m = {
        "grama": criar_material("Grama da ilha", (0.115, 0.39, 0.018)),
        "grama_clara": criar_material("Grama clara", (0.15, 0.46, 0.025)),
        "grama_escura": criar_material("Grama escura", (0.10, 0.35, 0.018)),
        "terra": criar_material("Terra da ilha", (0.28, 0.125, 0.037)),
        "terra_clara": criar_material("Terra dourada", (0.38, 0.18, 0.055)),
        "terra_escura": criar_material("Terra escura", (0.20, 0.080, 0.023)),
        "madeira": criar_material("Madeira da ilha", (0.41, 0.20, 0.058)),
        "pedra": criar_material("Pedra da ilha", (0.05, 0.074, 0.096)),
        "folha": criar_material("Folhas", (0.08, 0.34, 0.095)),
        "broto": criar_material("Brotos", (0.28, 0.61, 0.12)),
        "ouro": criar_material("Ouro", (0.92, 0.40, 0.045), metal=0.6),
        "ouro_claro": criar_material("Ouro claro", (1.0, 0.67, 0.10), metal=0.45),
        "lilas": criar_material("Criatura lilás", (0.45, 0.16, 0.69)),
        "coral": criar_material("Criatura coral", (0.92, 0.20, 0.12)),
        "azul": criar_material("Criatura azul", (0.11, 0.32, 0.80)),
        "olho": criar_material("Marfim", (0.92, 0.89, 0.71)),
        "escuro": criar_material("Berinjela", (0.07, 0.028, 0.09)),
    }
    for cor in ("grama", "grama_clara", "grama_escura", "terra", "terra_clara", "terra_escura", "madeira"):
        aplicar_textura(m[cor], f"Textura dos terraços - {cor}", madeira=cor == "madeira")

    criar_base(c["Cenario_Base"], m)
    criar_gramado("Gramado principal", 0, 0, 0, 10, 8, c["Cenario_Base"], m, coberturas=TERRACOS)
    criar_rampa_e_ponte(c["Plataformas"], c["Pontes"], m)
    criar_decoracao(c["Decoracao"], m)
    moeda = criar_moeda(-3.95, 2.0, ALTURA_TORRE + 0.43, c["Moedas"], m)
    moeda.rotation_euler.z = math.radians(204)
    for x, y, z in ((-3.19, 2.0, ALTURA_TORRE + 0.43),
                    (-0.55, 1.55, 0.46), (0.12, 1.72, 0.46)):
        criar_moeda(x, y, z, c["Moedas"], m)
    criar_personagem("Criatura lilás", 1.677, -1.72, ALTURA_TERRACO, c["Personagens"], m, "lilas")
    criar_personagem("Criatura coral", 2.62, -2.30, ALTURA_TERRACO, c["Personagens"], m, "coral")
    criar_personagem("Criatura azul", 3.31, 2.45, ALTURA_MIRANTE, c["Personagens"], m, "azul")
    criar_personagem("Criatura do patamar", -3.53, -1.31, 0.85, c["Personagens"], m, "azul")
    configurar_camera(cena, c["Camera"])
    configurar_luzes(cena, c["Iluminacao"])

    cena.frame_start = 1
    cena.frame_end = 1
    cena.frame_set(1)
    cena.render.engine = "CYCLES"
    cena.cycles.samples = 24
    cena.cycles.use_denoising = True
    cena.render.resolution_x = 1280
    cena.render.resolution_y = 720
    cena.render.resolution_percentage = 100
    cena.render.image_settings.file_format = "PNG"
    cena.render.filepath = "//render_final.png"
    criar_ceu(cena, c["Camera"])
    tela = bpy.context.screen
    if tela:
        for area in tela.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.shading.color_type = "MATERIAL"
    return cena


if __name__ == "__main__":
    criar_cenario()
    # No editor Scripting, use Salvar Como e Renderizar Imagem manualmente.
    if bpy.app.background:
        pasta = Path(__file__).resolve().parent
        bpy.ops.wm.save_as_mainfile(filepath=str(pasta / "cenario_mario.blend"))
        bpy.ops.render.render(write_still=True)

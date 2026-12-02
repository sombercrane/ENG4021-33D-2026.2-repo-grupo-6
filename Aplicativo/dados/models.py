
# Create your models here.
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class Predio(models.Model):
    id_predio = models.BigAutoField(primary_key=True)
    nome = models.CharField(max_length=150)
    sigla = models.CharField(max_length=30)
    descricao = models.TextField(blank=True)
    endereco = models.CharField(max_length=255)
    imagem_mapa = models.ImageField(upload_to="predios/", blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    orientacao_chegada = models.TextField(
        blank=True, help_text="Referência no térreo para encontrar os acessos aos demais andares.",
    )
    fonte_orientacao_chegada = models.URLField(blank=True, help_text="Página institucional da referência de chegada.")

    class Meta:
        verbose_name = "prédio"
        verbose_name_plural = "prédios"

    def __str__(self):
        return f"{self.sigla} — {self.nome}"


class Andar(models.Model):
    id_andar = models.BigAutoField(primary_key=True)
    predio = models.ForeignKey(
        Predio,
        on_delete=models.CASCADE,
        related_name="andares",
        db_column="id_predio",
    )
    numero = models.IntegerField()
    nome = models.CharField(max_length=100)
    imagem_mapa = models.ImageField(upload_to="andares/", blank=True)
    descricao = models.TextField(blank=True)
    orientacao_navegacao = models.TextField(
        blank=True, help_text="Orientação oficial exibida quando o traçado interno ainda não estiver cadastrado.",
    )
    fonte_orientacao = models.URLField(blank=True, help_text="Página institucional da orientação de acesso.")
    planta_publicada = models.URLField(blank=True, help_text="Link para uma imagem, PDF ou página com a planta de referência do andar ou setor.")
    titulo_planta_publicada = models.CharField(
        max_length=120, blank=True, help_text="Identifique o setor mostrado quando a planta cobrir só parte do andar.",
    )

    def __str__(self):
        return f"{self.predio.sigla} - {self.nome}"

    def clean(self):
        super().clean()
        if (
            self.pk and Andar.objects.filter(pk=self.pk).exclude(predio_id=self.predio_id).exists()
            and (self.pontos.exists() or self.espacos.exists())
        ):
            raise ValidationError({"predio": "Desvincule os pontos e espaços antes de mudar o prédio do andar."})


class TipoEspaco(models.Model):
    id_tipo = models.BigAutoField(primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField(blank=True)
    icone = models.CharField(max_length=100, blank=True)
    cor = models.CharField(max_length=7, blank=True, help_text="Ex.: #1E88E5")

    class Meta:
        verbose_name = "tipo de espaço"
        verbose_name_plural = "tipos de espaço"

    def __str__(self):
        return self.nome


class Espaco(models.Model):
    id_espaco = models.BigAutoField(primary_key=True)
    andar = models.ForeignKey(
        Andar,
        on_delete=models.CASCADE,
        related_name="espacos",
        db_column="id_andar",
    )
    tipo = models.ForeignKey(
        TipoEspaco,
        on_delete=models.PROTECT,
        related_name="espacos",
        db_column="id_tipo",
    )
    nome = models.CharField(max_length=150)
    codigo = models.CharField(max_length=50)
    descricao = models.TextField(blank=True)
    fonte_localizacao = models.URLField(blank=True, help_text="Página institucional que identifica o espaço.")
    posicao_x = models.FloatField(null=True, blank=True)
    posicao_y = models.FloatField(null=True, blank=True)
    latitude = models.DecimalField(
        max_digits=10, decimal_places=7, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=10, decimal_places=7, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    foto = models.ImageField(upload_to="espacos/", blank=True)
    acessivel = models.BooleanField(default=False)
    publicado = models.BooleanField(
        default=True,
        help_text="Exibe o espaço no catálogo, nas plantas e no planejamento de rotas do portal.",
    )
    observacoes = models.TextField(blank=True)
    ponto_acesso = models.ForeignKey(
        "Ponto",
        on_delete=models.RESTRICT,
        related_name="espacos_atendidos",
        null=True,
        blank=True,
        verbose_name="ponto de acesso",
        help_text="Ponto da rota que dá acesso ao espaço. Deve estar no mesmo andar.",
    )

    class Meta:
        verbose_name = "espaço"
        verbose_name_plural = "espaços"

    def __str__(self):
        return f"{self.codigo} - {self.nome}"

    def clean(self):
        super().clean()
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError("Preencha a latitude e a longitude juntas.")
        if self.ponto_acesso_id and not Ponto.objects.filter(
            pk=self.ponto_acesso_id, andar_id=self.andar_id,
        ).exists():
            raise ValidationError({"ponto_acesso": "Escolha um ponto no mesmo andar do espaço."})


class TipoPonto(models.Model):
    id_tipo_ponto = models.BigAutoField(primary_key=True)
    nome = models.CharField(max_length=100)
    descricao = models.TextField(blank=True)
    icone = models.CharField(max_length=100, blank=True)
    cor = models.CharField(max_length=7, blank=True, help_text="Ex.: #1E88E5")

    class Meta:
        verbose_name = "tipo de ponto"
        verbose_name_plural = "tipos de ponto"

    def __str__(self):
        return self.nome


class Ponto(models.Model):
    id_ponto = models.BigAutoField(primary_key=True)
    andar = models.ForeignKey(
        Andar,
        on_delete=models.CASCADE,
        related_name="pontos",
        db_column="id_andar",
    )
    tipo_ponto = models.ForeignKey(
        TipoPonto,
        on_delete=models.PROTECT,
        related_name="pontos",
        db_column="id_tipo_ponto",
    )
    nome = models.CharField(max_length=150)
    posicao_x = models.FloatField(null=True, blank=True)
    posicao_y = models.FloatField(null=True, blank=True)
    descricao = models.TextField(blank=True)

    def __str__(self):
        return f"{self.nome} — {self.andar}"

    def clean(self):
        super().clean()
        if (
            self.pk and Ponto.objects.filter(pk=self.pk).exclude(andar_id=self.andar_id).exists()
            and (self.conexoes_de_saida.exists() or self.conexoes_de_chegada.exists()
                 or self.espacos_atendidos.exists() or hasattr(self, "acesso_externo"))
        ):
            raise ValidationError({"andar": "Desvincule os espaços, conexões e acessos antes de mudar o andar."})


class Conexao(models.Model):
    class Tipo(models.TextChoices):
        A_CONFIRMAR = "a_confirmar", "A confirmar"
        CORREDOR = "corredor", "Corredor"
        PASSAGEM = "passagem", "Passagem"
        ESCADA = "escada", "Escada"
        ELEVADOR = "elevador", "Elevador"
        RAMPA = "rampa", "Rampa"

    TIPOS_ENTRE_ANDARES = (Tipo.ESCADA, Tipo.ELEVADOR, Tipo.RAMPA)
    TIPOS_ACESSIVEIS = (Tipo.CORREDOR, Tipo.PASSAGEM, Tipo.ELEVADOR, Tipo.RAMPA)

    origem = models.ForeignKey(Ponto, on_delete=models.CASCADE, related_name="conexoes_de_saida")
    destino = models.ForeignKey(Ponto, on_delete=models.CASCADE, related_name="conexoes_de_chegada")
    tipo = models.CharField("tipo de trecho", max_length=12, choices=Tipo.choices)
    nome = models.CharField(
        "nome do trecho", max_length=150, blank=True,
        help_text="Identifique o trecho, por exemplo Corredor leste ou Elevador B.",
    )
    distancia_m = models.FloatField(
        "distância em metros", null=True, blank=True, validators=[MinValueValidator(0.01)],
    )
    observacoes = models.TextField("observações", blank=True)
    validada = models.BooleanField(
        default=True, help_text="Marque após confirmar o trajeto, a distância e o tipo do trecho.",
    )
    bidirecional = models.BooleanField(
        default=True,
        help_text="Quando desmarcado, o trecho só pode ser percorrido da origem ao destino.",
    )
    acessibilidade_verificada = models.BooleanField(
        default=False,
        help_text="Marque após verificar a largura, os desníveis e as condições de passagem em todo o trecho.",
    )

    class Meta:
        verbose_name = "conexão interna"
        verbose_name_plural = "conexões internas"
        constraints = [
            models.CheckConstraint(condition=~Q(origem=F("destino")), name="conexao_pontos_distintos"),
            models.CheckConstraint(
                condition=Q(distancia_m__gt=0) | Q(distancia_m__isnull=True),
                name="conexao_distancia_positiva",
            ),
            models.CheckConstraint(
                condition=Q(validada=False) | (Q(distancia_m__isnull=False) & ~Q(tipo="a_confirmar")),
                name="conexao_validada_tem_distancia_e_tipo",
            ),
            models.CheckConstraint(
                condition=Q(acessibilidade_verificada=False) | Q(validada=True),
                name="conexao_acessivel_requer_validacao",
            ),
            models.CheckConstraint(
                condition=~Q(tipo="escada", acessibilidade_verificada=True),
                name="conexao_escada_sem_acessibilidade",
            ),
        ]

    def __str__(self):
        return f"{self.origem} → {self.destino}"

    def clean(self):
        super().clean()
        if self.validada and (not self.distancia_m or self.tipo == self.Tipo.A_CONFIRMAR):
            raise ValidationError({"validada": "Informe a distância medida e o tipo antes de validar."})
        if self.tipo == self.Tipo.ESCADA and self.acessibilidade_verificada:
            raise ValidationError({"acessibilidade_verificada": "Uma escada não é um trecho sem degraus."})
        if self.acessibilidade_verificada and not self.validada:
            raise ValidationError({"acessibilidade_verificada": "Valide o trecho antes de marcar a acessibilidade."})
        if not self.origem_id or not self.destino_id:
            return

        try:
            origem, destino = self.origem.andar, self.destino.andar
        except Ponto.DoesNotExist:
            return  # A validação da chave estrangeira informa o ponto inválido.

        if origem.predio_id != destino.predio_id:
            raise ValidationError({"destino": "Os dois pontos devem pertencer ao mesmo prédio."})
        if origem.pk != destino.pk and self.tipo not in (*self.TIPOS_ENTRE_ANDARES, self.Tipo.A_CONFIRMAR):
            raise ValidationError({"tipo": "Use escada, elevador ou rampa para ligar andares."})


class AcessoExterno(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada"
        CAMINHO = "caminho", "Marco de caminho"

    ponto = models.OneToOneField(
        Ponto, on_delete=models.CASCADE, related_name="acesso_externo",
        null=True, blank=True,
        help_text="Vincule um ponto interno para conectar uma entrada aos trajetos do prédio.",
    )
    nome = models.CharField(max_length=150, blank=True)
    tipo = models.CharField(max_length=7, choices=Tipo.choices, default=Tipo.ENTRADA)
    latitude = models.DecimalField(
        max_digits=10, decimal_places=7, validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=10, decimal_places=7, validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    acessibilidade_verificada = models.BooleanField(
        default=False, help_text="Marque após verificar as condições de passagem neste ponto.",
    )

    class Meta:
        verbose_name = "ponto externo"
        verbose_name_plural = "pontos externos"
        constraints = [
            models.CheckConstraint(
                condition=Q(ponto__isnull=False) | ~Q(nome=""), name="ponto_externo_identificado",
            ),
            models.CheckConstraint(
                condition=Q(ponto__isnull=True) | Q(tipo="entrada"), name="ponto_externo_vinculo_entrada",
            ),
        ]

    def __str__(self):
        return self.nome or str(self.ponto)


def validar_geometria_externa(geometria):
    if not isinstance(geometria, list) or any(
        not isinstance(par, list) or len(par) != 2
        or type(par[0]) not in (int, float) or type(par[1]) not in (int, float)
        or not (-90 <= par[0] <= 90 and -180 <= par[1] <= 180)
        for par in geometria
    ):
        raise ValidationError("Informe uma lista de pares [latitude, longitude].")


class ConexaoExterna(models.Model):
    class Tipo(models.TextChoices):
        CAMINHO = "caminho", "Caminho"
        RAMPA = "rampa", "Rampa"
        ESCADA = "escada", "Escada"

    origem = models.ForeignKey(AcessoExterno, on_delete=models.CASCADE, related_name="conexoes_de_saida")
    destino = models.ForeignKey(AcessoExterno, on_delete=models.CASCADE, related_name="conexoes_de_chegada")
    nome = models.CharField(max_length=150)
    tipo = models.CharField(max_length=7, choices=Tipo.choices, default=Tipo.CAMINHO)
    distancia_m = models.FloatField("distância medida em metros", validators=[MinValueValidator(0.01)])
    geometria = models.JSONField(
        default=list, blank=True, validators=[validar_geometria_externa],
        help_text="Pares [latitude, longitude] das curvas do caminho, da origem ao destino. Use [] para um trecho reto.",
    )
    bidirecional = models.BooleanField(default=True)
    validada = models.BooleanField(default=False, help_text="Marque após conferir o caminho e a geometria no local.")
    acessibilidade_verificada = models.BooleanField(
        default=False, help_text="Marque após verificar que todo o caminho é acessível e sem degraus.",
    )

    class Meta:
        verbose_name = "conexão externa"
        verbose_name_plural = "conexões externas"
        constraints = [
            models.CheckConstraint(condition=~Q(origem=F("destino")), name="conexao_externa_pontos_distintos"),
            models.CheckConstraint(condition=Q(distancia_m__gt=0), name="conexao_externa_distancia_positiva"),
            models.CheckConstraint(
                condition=Q(acessibilidade_verificada=False) | Q(validada=True),
                name="conexao_externa_acessivel_validada",
            ),
            models.CheckConstraint(
                condition=~Q(tipo="escada", acessibilidade_verificada=True),
                name="conexao_externa_escada_sem_acessibilidade",
            ),
        ]

    def __str__(self):
        return self.nome

    def clean(self):
        super().clean()
        if self.acessibilidade_verificada and self.tipo == self.Tipo.ESCADA:
            raise ValidationError({"acessibilidade_verificada": "Uma escada não é um trecho sem degraus."})


class RegistroInventario(models.Model):
    class Situacao(models.TextChoices):
        PUBLICADO = "Local publicado", "Local publicado"
        PARCIAL = "Local parcial", "Local parcial"
        REFERENCIA_2024 = "Referência 2024", "Referência 2024"
        REFERENCIA_ANTERIOR = "Referência anterior", "Referência anterior"
        DIVERGENCIA = "Conferir divergência", "Conferir divergência"
        CONFERIR = "Conferir localização", "Conferir localização"

    identificador = models.CharField(max_length=20, primary_key=True)
    nome = models.CharField(max_length=150)
    categoria = models.CharField(max_length=100)
    setor = models.CharField("prédio / setor publicado", max_length=150)
    pavimento_publicado = models.CharField(max_length=100)
    codigo_publicado = models.CharField(max_length=100)
    situacao = models.CharField("situação da localização", max_length=30, choices=Situacao.choices)
    referencia_fisica = models.TextField("referência física", blank=True)
    observacoes = models.TextField(blank=True)
    epoca_fonte = models.CharField("época da fonte", max_length=100)
    data_consulta = models.DateField("data de consulta")
    fontes = models.JSONField(default=list)
    espaco = models.ForeignKey(
        Espaco, on_delete=models.SET_NULL, null=True, blank=True, related_name="registros_inventario",
    )
    predio = models.ForeignKey(
        Predio, on_delete=models.SET_NULL, null=True, blank=True, related_name="registros_inventario",
    )
    acesso_externo = models.ForeignKey(
        AcessoExterno, on_delete=models.SET_NULL, null=True, blank=True, related_name="registros_inventario",
    )

    class Meta:
        ordering = ["identificador"]
        verbose_name = "registro do inventário"
        verbose_name_plural = "registros do inventário"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(espaco__isnull=True, predio__isnull=True)
                    | Q(espaco__isnull=True, acesso_externo__isnull=True)
                    | Q(predio__isnull=True, acesso_externo__isnull=True)
                ),
                name="registro_inventario_vinculo_unico",
                violation_error_message="Vincule o registro a um único local.",
            ),
        ]

    def __str__(self):
        return f"{self.identificador} — {self.nome}"


class Administrador(models.Model):
    id_admin = models.BigAutoField(primary_key=True)
    nome = models.CharField(max_length=150)
    email = models.EmailField()
    # Salve aqui somente uma senha criptografada (hash), nunca a senha em texto.
    senha = models.CharField(max_length=128)
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return self.nome


class Aula(models.Model):
    DIAS_SEMANA = [
        (0, "Segunda-feira"),
        (1, "Terça-feira"),
        (2, "Quarta-feira"),
        (3, "Quinta-feira"),
        (4, "Sexta-feira"),
        (5, "Sábado"),
        (6, "Domingo"),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="aulas",
    )
    disciplina = models.CharField(max_length=150)
    turma = models.CharField(max_length=40, blank=True)
    dia_semana = models.PositiveSmallIntegerField(
        choices=DIAS_SEMANA,
    )
    horario_inicio = models.TimeField()
    horario_fim = models.TimeField()
    codigo_sala = models.CharField("código da sala", max_length=50, blank=True)
    sala = models.ForeignKey(
        Espaco,
        on_delete=models.PROTECT,
        related_name="aulas",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["dia_semana", "horario_inicio", "pk"]
        verbose_name = "aula"
        verbose_name_plural = "aulas"

    def clean(self):
        super().clean()
        if (
            self.horario_inicio
            and self.horario_fim
            and self.horario_fim <= self.horario_inicio
        ):
            raise ValidationError({
                "horario_fim":
                    "O término deve ser depois do início da aula."
            })

    def __str__(self):
        return (
            f"{self.disciplina} — "
            f"{self.get_dia_semana_display()} "
            f"{self.horario_inicio:%H:%M}"
        )

    @property
    def problema_sala(self):
        if not self.sala_id:
            if self.codigo_sala:
                return f"A sala {self.codigo_sala} ainda precisa ser vinculada ao catálogo."
            return "Vincule a aula a um espaço do catálogo."
        if not self.sala.publicado:
            return f"O cadastro da sala {self.sala.codigo} está em revisão."
        codigo = self.codigo_sala.strip().casefold()
        if codigo and codigo != self.sala.codigo.strip().casefold():
            return f"O código registrado {self.codigo_sala} diverge do código atual {self.sala.codigo}. Revise o vínculo."
        return ""

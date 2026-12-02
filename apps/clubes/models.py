from datetime import date

from apps.customauth.models import Usuario
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Create your models here.
# definir classes modelos
# Ciclo, Club, Disciplina, Categoria, Entrenador, Examen y Socio por perfil de club.

class Ciclo(models.Model):
    año = models.IntegerField(unique=True, validators=[MinValueValidator(2000), MaxValueValidator(date.today().year + 1)])
    #fecha_inicio = models.DateField()
    #fecha_fin = models.DateField()

    def __str__(self):
        return str(self.año)
    
class Disciplina(models.Model):
   
    nombre = models.CharField(max_length=100, help_text="@Ingrese el nombre de la disciplina")  
    descripcion = models.TextField(help_text="@Ingrese la descripción de la disciplina")
   
    def __str__(self):
        return self.nombre
   

class Club(models.Model):
    nombre = models.CharField(max_length=100)
    direccion = models.CharField(max_length=200)
    telefono = models.CharField(max_length=15)
    email = models.EmailField()
    fecha_fundacion = models.DateField()

    disciplinas = models.ManyToManyField(Disciplina, related_name='clubes_suscritos', blank=True)
    ciclos = models.ManyToManyField(Ciclo, through='CicloClub', related_name='clubes_participantes', blank=True)

    def __str__(self):
        return self.nombre

    class Meta:
        verbose_name = "Club"
        verbose_name_plural = "Clubes"
        permissions = (
            ('asignar_usuario_gestion', "Puede asignar usuarios de gestión al club"),
            ('asignar_entrenador', "Puede asignar entrenadores al club"),
            ('asignar_socio', "Puede asignar socios al club"),
            ('suscribir_club_a_disciplina', "Puede suscribir al club a una disciplina"),
            ('gestionar_club', "Puede gestionar un club y sus recursos"),
        )


class CicloClub(models.Model):
    club = models.ForeignKey(Club, on_delete=models.CASCADE)
    ciclo = models.ForeignKey(Ciclo, on_delete=models.CASCADE)
    
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()

    def clean(self):
        super().clean()
        errores = {}

        if self.ciclo_id:
            año_ciclo = self.ciclo.año
            if self.fecha_inicio and self.fecha_inicio.year != año_ciclo:
                errores['fecha_inicio'] = 'La fecha de inicio debe pertenecer al año del ciclo.'
            if self.fecha_fin and self.fecha_fin.year != año_ciclo:
                errores['fecha_fin'] = 'La fecha de fin debe pertenecer al año del ciclo.'

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ('club', 'ciclo') 
        verbose_name = "Suscripción a Ciclo"
        verbose_name_plural = "Suscripciones a Ciclos"
        permissions = (
            ('suscribirse_a_ciclo', "Puede suscribir al club a un ciclo"),)

    def __str__(self):
        return f"{self.club.nombre} - Ciclo {self.ciclo.año}"

    class Meta:
        verbose_name = "Suscripción a Ciclo"
        verbose_name_plural = "Suscripciones a Ciclos"
        permissions = (
            ('suscribirse_a_ciclo', "Puede suscribir al club a un ciclo"),)


class Socio(models.Model):
    es_deportista = models.BooleanField(default=False, help_text="@Indica si el socio es deportista o no")   
    es_tutor = models.BooleanField(default=False, help_text="@Indica si el socio es tutor o no")
    apto_medico = models.FileField(upload_to='apto_medico/', blank=True)
    tutor_responsable = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, help_text="@Ingrese el tutor responsable del socio")

    perfil_club = models.OneToOneField(
        'customauth.PerfilClub',
        on_delete=models.CASCADE,
        related_name='socio',
    )
    
    def __str__(self):
        return str(self.perfil_club.perfil)
    
    @property
    def es_menor_edad(self):
        fecha_nacimiento = self.perfil_club.perfil.fecha_nacimiento
        if not fecha_nacimiento:
            raise ValueError('Debe definir fecha de nacimiento.')
        hoy = date.today()
        edad = (
            hoy.year
            - fecha_nacimiento.year
            -(
                (hoy.month, hoy.day)
                <(fecha_nacimiento.month, fecha_nacimiento.day)
            )
        )
        return edad < 18
    
class Entrenador(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE)
    club = models.ManyToManyField(Club, related_name='entrenadores')
    experiencia = models.IntegerField(validators=[MinValueValidator(0)], help_text="@Ingrese la cantidad de años de experiencia del entrenador")

    def __str__(self):
        return f"{self.usuario.perfil.nombre} {self.usuario.perfil.apellido}"   


class AsignacionEntrenador(models.Model):
    entrenador = models.ForeignKey(
        Entrenador,
        on_delete=models.CASCADE,
        related_name='asignaciones',
    )
    perfil_club = models.ForeignKey(
        'customauth.PerfilClub',
        on_delete=models.CASCADE,
        related_name='asignaciones_entrenadores',
    )
    disciplina = models.ForeignKey(Disciplina, on_delete=models.CASCADE)
    categoria = models.ForeignKey('Categoria', on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('entrenador', 'perfil_club', 'disciplina', 'categoria'),
                name='uniq_entrenador_club_disc_categoria',
            ),
        ]

    def clean(self):
        super().clean()
        errores = {}

        if self.perfil_club_id and self.entrenador_id:
            if (
                self.perfil_club.perfil.usuario_id
                != self.entrenador.usuario_id
            ):
                errores['perfil_club'] = (
                    'La membresía debe corresponder al perfil del entrenador.'
                )
            elif not self.entrenador.club.filter(
                pk=self.perfil_club.club_id
            ).exists():
                errores['perfil_club'] = (
                    'El entrenador debe estar asociado al club de la membresía.'
                )

        if self.perfil_club_id and self.disciplina_id:
            if not self.perfil_club.club.disciplinas.filter(
                pk=self.disciplina_id
            ).exists():
                errores['disciplina'] = (
                    'El club debe estar suscripto a esta disciplina.'
                )

        if self.perfil_club_id and self.categoria_id:
            if self.categoria.club_id != self.perfil_club.club_id:
                errores['categoria'] = (
                    'La categoría debe pertenecer al club seleccionado.'
                )
            elif self.disciplina_id and not self.categoria.disciplina.filter(
                pk=self.disciplina_id
            ).exists():
                errores['categoria'] = (
                    'La categoría debe estar asociada a la disciplina seleccionada.'
                )

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class Categoria(models.Model):
   
    nombre = models.CharField(max_length=100, help_text="@Ingrese el nombre de la categoría")
    descripcion = models.TextField(blank=True, help_text="@Ingrese la descripción de la categoría")
    edad_minima = models.IntegerField(validators=[MinValueValidator(0)], help_text="@Ingrese la edad mínima de la categoría")
    edad_maxima = models.IntegerField(validators=[MinValueValidator(0)], help_text="@Ingrese la edad máxima de la categoría")
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="categorias",
        null=True,
    )
    disciplina = models.ManyToManyField(Disciplina, related_name="categorias")

    def __str__(self):
        return self.nombre  
    
    def clean(self):
        super().clean()
        if (
            self.edad_minima is not None
            and self.edad_maxima is not None
            and self.edad_minima >= self.edad_maxima
        ):
            raise ValidationError({
                "edad_maxima": "La edad máxima debe ser mayor que la edad mínima."
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

class Fichaje(models.Model):
  
    socio = models.ForeignKey(Socio, on_delete=models.CASCADE, related_name='fichajes')
    disciplina = models.ForeignKey(Disciplina, on_delete=models.CASCADE)
    categoria = models.ForeignKey(Categoria, on_delete=models.CASCADE)
    fecha_fichaje = models.DateField(help_text="@Ingrese la fecha de fichaje del socio")
    is_active = models.BooleanField(default=True, help_text="@Indica si el fichaje está activo o no")
    ciclo = models.ForeignKey(Ciclo, on_delete=models.CASCADE, blank=True, null=True)

    def save(self, *args,**kwargs):
        super().save(*args, **kwargs)

        if self.socio and not self.socio.es_deportista:
            self.socio.es_deportista = True
            self.socio.save(update_fields=['es_deportista'])

    def __str__(self):
        perfil = self.socio.perfil_club.perfil
        descripcion = (
            f"{perfil.nombre} {perfil.apellido} - "
            f"{self.disciplina.nombre} - {self.categoria.nombre}"
        )
        if self.ciclo_id:
            descripcion += f" - {self.ciclo.año}"
        return descripcion

class ParametroEvaluacion(models.Model):
    class TipoDato(models.TextChoices):
        ENTERO = 'entero', 'Entero'
        DECIMAL = 'decimal', 'Decimal'
        TIEMPO = 'tiempo', 'Tiempo'

    planilla = models.ForeignKey(
        'PlanillaExamen',
        on_delete=models.CASCADE,
        related_name='parametros',
    )
    nombre = models.CharField(
        max_length=100,
        help_text="@Ingrese el nombre del parámetro de evaluación",
    )
    unidad_medida = models.CharField(
        max_length=200,
        help_text="@Ingrese la unidad de medida del parámetro de evaluación",
    )
    tipo_dato = models.CharField(
        max_length=10,
        choices=TipoDato.choices,
        help_text="@Ingrese el tipo de dato del parámetro de evaluación",
    )

    def __str__(self):
        return self.nombre

    def clean(self):
        super().clean()
        if self.pk and self.metricas_registradas.exists():
            anterior = ParametroEvaluacion.objects.only(
                'planilla_id',
                'tipo_dato',
                'unidad_medida',
            ).get(pk=self.pk)
            errores = {}
            if self.planilla_id != anterior.planilla_id:
                errores['planilla'] = (
                    'No se puede cambiar de planilla un parámetro con resultados.'
                )
            if self.tipo_dato != anterior.tipo_dato:
                errores['tipo_dato'] = (
                    'No se puede cambiar el tipo de dato de un parámetro '
                    'con resultados.'
                )
            if self.unidad_medida != anterior.unidad_medida:
                errores['unidad_medida'] = (
                    'No se puede cambiar la unidad de un parámetro '
                    'con resultados.'
                )
            if errores:
                raise ValidationError(errores)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class PlanillaExamen(models.Model):
    nombre = models.CharField(max_length=100, help_text="@Ingrese el nombre del examen")
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name='planillas_examen',
        null=True,
        blank=True,
    )

    def clean(self):
        super().clean()
        if self.pk and self.resultados.exists():
            club_anterior_id = PlanillaExamen.objects.filter(
                pk=self.pk,
            ).values_list('club_id', flat=True).first()
            if self.club_id != club_anterior_id:
                raise ValidationError({
                    'club': (
                        'No se puede cambiar el alcance de una planilla '
                        'que ya tiene resultados.'
                    )
                })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class ResultadoExamen(models.Model):
    planilla = models.ForeignKey(
        PlanillaExamen,
        on_delete=models.CASCADE,
        related_name='resultados',
    )
    fichaje = models.ForeignKey(
        Fichaje,
        on_delete=models.CASCADE,
        related_name='resultados_examen',
    )
    fecha_test = models.DateField(help_text="@Ingrese la fecha del resultado del examen")
    observaciones = models.TextField(help_text="@Ingrese las observaciones del resultado del examen", blank=True, null=True)

    def clean(self):
        super().clean()
        if (
            self.planilla_id
            and self.fichaje_id
            and self.planilla.club_id
            and self.planilla.club_id != self.fichaje.socio.perfil_club.club_id
        ):
            raise ValidationError({
                'planilla': 'La planilla no pertenece al club del fichaje evaluado.'
            })

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        perfil = self.fichaje.socio.perfil_club.perfil
        return (
            f"{perfil.nombre} {perfil.apellido} - {self.planilla.nombre} - "
            f"{self.fecha_test}"
        )


class MetricaRegistrada(models.Model):

    resultado = models.ForeignKey(
        ResultadoExamen,
        on_delete=models.CASCADE,
        related_name='metricas',
    )
    parametro = models.ForeignKey(
        ParametroEvaluacion,
        on_delete=models.CASCADE,
        related_name='metricas_registradas',
    )
    valor_entero = models.IntegerField(help_text="@Ingrese el valor de la métrica registrada",null=True, blank=True)
    valor_decimal = models.DecimalField(max_digits=10, decimal_places=2, help_text="@Ingrese el valor de la métrica registrada",null=True, blank=True)
    valor_tiempo = models.DurationField(help_text="@Ingrese el valor de la métrica registrada",null=True, blank=True)
    observaciones = models.TextField(help_text="@Ingrese las observaciones de la métrica registrada", blank=True, null=True)

    def clean(self):
        super().clean()
        errores = {}
        valores = {
            ParametroEvaluacion.TipoDato.ENTERO: self.valor_entero,
            ParametroEvaluacion.TipoDato.DECIMAL: self.valor_decimal,
            ParametroEvaluacion.TipoDato.TIEMPO: self.valor_tiempo,
        }
        valores_cargados = [
            nombre for nombre, valor in (
                ('valor_entero', self.valor_entero),
                ('valor_decimal', self.valor_decimal),
                ('valor_tiempo', self.valor_tiempo),
            )
            if valor is not None
        ]
        if len(valores_cargados) != 1:
            errores['valor_entero'] = (
                'Debe registrar exactamente un valor para el parámetro.'
            )
        elif self.parametro_id:
            if self.parametro.tipo_dato not in valores:
                errores['parametro'] = 'El parámetro tiene un tipo de dato inválido.'
            elif valores[self.parametro.tipo_dato] is None:
                errores[valores_cargados[0]] = (
                    'El valor registrado no coincide con el tipo de dato del parámetro.'
                )

        if (
            self.resultado_id
            and self.parametro_id
            and self.resultado.planilla_id != self.parametro.planilla_id
        ):
            errores['parametro'] = (
                'El parámetro no pertenece a la planilla del examen.'
            )

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('resultado', 'parametro'),
                name='uniq_resultado_parametro_examen',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        valor_entero__isnull=False,
                        valor_decimal__isnull=True,
                        valor_tiempo__isnull=True,
                    )
                    | models.Q(
                        valor_entero__isnull=True,
                        valor_decimal__isnull=False,
                        valor_tiempo__isnull=True,
                    )
                    | models.Q(
                        valor_entero__isnull=True,
                        valor_decimal__isnull=True,
                        valor_tiempo__isnull=False,
                    )
                ),
                name='metric_exactly_one_value',
            ),
        ]

    def __str__(self):
        valor = {
            ParametroEvaluacion.TipoDato.ENTERO: self.valor_entero,
            ParametroEvaluacion.TipoDato.DECIMAL: self.valor_decimal,
            ParametroEvaluacion.TipoDato.TIEMPO: self.valor_tiempo,
        }[self.parametro.tipo_dato]
        return f"{self.parametro.nombre}: {valor}"
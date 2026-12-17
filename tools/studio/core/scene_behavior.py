"""Pure, per-instance behavior contract. No Qt, file I/O or GPU."""
import math

def defaults():
    return {'controlled': False, 'speed': 6.0, 'animation_rate': 0.60}

def validate(value):
    if type(value) is not dict or set(value) != set(defaults()):
        raise ValueError('Campos de comportamento inválidos')
    if type(value['controlled']) is not bool:
        raise ValueError('Controle deve ser booleano')
    for key,lo,hi in [('speed',0.25,30.0),('animation_rate',0.0,2.0)]:
        v=value[key]
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError('Comportamento inválido: '+key)
    return value

def of(instance):
    return validate(instance.get('behavior', defaults()))

def native(instance):
    b=of(instance)
    return (b['speed'] if b['controlled'] else 0.0, b['animation_rate'])

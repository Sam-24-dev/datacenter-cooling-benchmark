"""Factores de la carga IT a partir de la planta. Extracto literal de un modulo anterior del Grupo 7: solo lo que usa el codigo publicado."""



def require(valid,message):
    if not valid:raise ValueError(message)


def norm(s):return (s or '').strip().casefold()


def expected_it(model):
    vertices,=[v['vertices'] for v in model['BuildingSurface:Detailed'].values() if v['surface_type'].lower()=='floor']
    xy=[(v['vertex_x_coordinate'],v['vertex_y_coordinate']) for v in vertices]
    area=abs(sum(x*b-y*a for (x,y),(a,b) in zip(xy,xy[1:]+xy[:1])))/2
    ite,=model['ElectricEquipment:ITE:AirCooled'].values()
    curve=model['Curve:Biquadratic'][ite['cpu_power_input_function_of_loading_and_air_temperature_curve_name']]
    require(curve['coefficient5_y_2']==curve['coefficient6_x_y']==curve['coefficient3_x_2']==0 and ite['design_fan_power_input_fraction']==0,'IT factors')
    require(ite['cpu_loading_schedule_name']=='Always On Discrete' and norm(ite['design_power_input_schedule_name'])=='datacenter equipment_sch','ITE model')
    return area*ite['watts_per_zone_floor_area'],curve['coefficient1_constant']+curve['coefficient2_x'],curve['coefficient4_y']

/**
 * Los 60 casos clínicos de la medición (Casos_clinicos_60_VetIA.xlsx).
 *
 * El código (V01, G03…) es lo que une cada medición con su caso: se elige en la
 * consulta y viaja con la historia. Los textos son de práctica, redactados para
 * dictar o escribir; no son pacientes reales. Solo se carga con los módulos de tesis.
 */
export interface CasoMedicion { id: string; tipo: string; paciente: string; texto: string }

export const CASOS_MEDICION: CasoMedicion[] = [
  {
    "id": "V01",
    "tipo": "Vacunación",
    "paciente": "Canino · Labrador · 2 meses · Macho · 4,2 kg",
    "texto": "Canino, Labrador, 2 meses, Macho, 4,2 kg. Motivo: primera vacunación. Hallazgos: activo, mucosas rosadas, T 38,6 °C. Diagnóstico presuntivo: paciente sano, apto para vacunar. Tratamiento: vacuna polivalente (moquillo, adenovirus, parvovirus), 1.ª dosis SC. Control: 2.ª dosis en 3 semanas."
  },
  {
    "id": "V02",
    "tipo": "Vacunación",
    "paciente": "Canino · Mestizo · 3 meses · Hembra · 6,8 kg",
    "texto": "Canino, Mestizo, 3 meses, Hembra, 6,8 kg. Motivo: segunda dosis de vacunas. Hallazgos: sana, T 38,5 °C, sin secreciones. Diagnóstico presuntivo: apta para vacunar. Tratamiento: 2.ª dosis de polivalente y 1.ª dosis de antirrábica SC. Control: 3.ª dosis de polivalente a las 16 semanas."
  },
  {
    "id": "V03",
    "tipo": "Vacunación",
    "paciente": "Canino · Schnauzer · 4 meses · Macho · 5,1 kg",
    "texto": "Canino, Schnauzer, 4 meses, Macho, 5,1 kg. Motivo: tercera dosis de vacunas. Hallazgos: activo, apetito normal, T 38,4 °C. Diagnóstico presuntivo: apto para vacunar. Tratamiento: 3.ª dosis de polivalente, cierre de la serie. Control: refuerzo al año de edad."
  },
  {
    "id": "V04",
    "tipo": "Vacunación",
    "paciente": "Canino · Poodle · 4 años · Hembra · 7,5 kg",
    "texto": "Canino, Poodle, 4 años, Hembra, 7,5 kg. Motivo: refuerzo anual. Hallazgos: sana, CC 5/9, T 38,5 °C. Diagnóstico presuntivo: apta para vacunar; última polivalente hace 3 años. Tratamiento: refuerzo de polivalente y antirrábica SC. Control: antirrábica en 12 meses."
  },
  {
    "id": "V05",
    "tipo": "Vacunación",
    "paciente": "Felino · Doméstico · 2 meses · Hembra · 1,1 kg",
    "texto": "Felino, Doméstico, 2 meses, Hembra, 1,1 kg. Motivo: primera vacunación. Hallazgos: activa, ojos y nariz limpios, T 38,7 °C. Diagnóstico presuntivo: sana, apta para vacunar. Tratamiento: triple felina (panleucopenia, herpesvirus, calicivirus), 1.ª dosis SC. Control: 2.ª dosis en 3 semanas."
  },
  {
    "id": "V06",
    "tipo": "Vacunación",
    "paciente": "Felino · Mestizo · 3 meses · Macho · 1,8 kg",
    "texto": "Felino, Mestizo, 3 meses, Macho, 1,8 kg. Motivo: segunda dosis de vacunas. Hallazgos: activo, sin estornudos, T 38,6 °C. Diagnóstico presuntivo: sano, apto para vacunar. Tratamiento: 2.ª dosis de triple felina SC. Control: 3.ª dosis y antirrábica a las 16 semanas."
  },
  {
    "id": "V07",
    "tipo": "Vacunación",
    "paciente": "Felino · Doméstico · 4 meses · Hembra · 2,6 kg",
    "texto": "Felino, Doméstico, 4 meses, Hembra, 2,6 kg. Motivo: tercera dosis de vacunas. Hallazgos: sana, mucosas rosadas, T 38,5 °C. Diagnóstico presuntivo: apta para vacunar. Tratamiento: 3.ª dosis de triple felina y antirrábica SC. Control: refuerzo al año de edad."
  },
  {
    "id": "V08",
    "tipo": "Vacunación",
    "paciente": "Felino · Persa · 3 años · Macho · 4,3 kg",
    "texto": "Felino, Persa, 3 años, Macho, 4,3 kg. Motivo: refuerzo anual. Hallazgos: sano, CC 5/9, T 38,6 °C. Diagnóstico presuntivo: apto para vacunar. Tratamiento: refuerzo de triple felina y antirrábica SC. Control: próximo refuerzo en 12 meses."
  },
  {
    "id": "D01",
    "tipo": "Desparasitación",
    "paciente": "Canino · Pastor alemán · 2 meses · Hembra · 5 kg",
    "texto": "Canino, Pastor alemán, 2 meses, Hembra, 5 kg. Motivo: desparasitación; abdomen abultado. Hallazgos: abdomen distendido, heces blandas, pelaje opaco. Diagnóstico presuntivo: parasitosis intestinal presunta. Tratamiento: fenbendazol 50 mg/kg VO c/24 h por 3 días. Control: repetir en 2 semanas."
  },
  {
    "id": "D02",
    "tipo": "Desparasitación",
    "paciente": "Canino · Mestizo · 5 años · Macho · 22 kg",
    "texto": "Canino, Mestizo, 5 años, Macho, 22 kg. Motivo: control antiparasitario de rutina. Hallazgos: sano, sin pulgas ni garrapatas. Diagnóstico presuntivo: sin parasitosis evidente. Tratamiento: antiparasitario interno de amplio espectro e isoxazolina oral, según peso. Control: repetir el interno en 3 meses."
  },
  {
    "id": "D03",
    "tipo": "Desparasitación",
    "paciente": "Canino · Pug · 3 años · Hembra · 9 kg",
    "texto": "Canino, Pug, 3 años, Hembra, 9 kg. Motivo: rascado intenso y pulgas. Hallazgos: pulgas y heces de pulga, eritema lumbosacro. Diagnóstico presuntivo: pulicosis con dermatitis leve. Tratamiento: isoxazolina oral según peso y limpieza del ambiente. Control: control en 30 días."
  },
  {
    "id": "D04",
    "tipo": "Desparasitación",
    "paciente": "Felino · Doméstico · 1 año · Macho · 3,9 kg",
    "texto": "Felino, Doméstico, 1 año, Macho, 3,9 kg. Motivo: pulgas y rascado. Hallazgos: heces de pulga en el pelaje, prurito. Diagnóstico presuntivo: pulicosis. Tratamiento: selamectina tópica 6 mg/kg y limpieza del ambiente. Control: control en 30 días."
  },
  {
    "id": "D05",
    "tipo": "Desparasitación",
    "paciente": "Felino · Mestizo · 3 meses · Hembra · 1,7 kg",
    "texto": "Felino, Mestizo, 3 meses, Hembra, 1,7 kg. Motivo: desparasitación; heces blandas. Hallazgos: abdomen levemente abultado, heces blandas. Diagnóstico presuntivo: parasitosis intestinal presunta. Tratamiento: pamoato de pirantel 20 mg/kg VO, dosis única. Control: repetir en 2 semanas."
  },
  {
    "id": "D06",
    "tipo": "Desparasitación",
    "paciente": "Canino · Labrador · 8 años · Hembra · 28 kg",
    "texto": "Canino, Labrador, 8 años, Hembra, 28 kg. Motivo: garrapatas en el cuerpo. Hallazgos: garrapatas en pabellones e interdigitales, mucosas rosadas. Diagnóstico presuntivo: infestación por garrapatas. Tratamiento: retiro manual, isoxazolina oral según peso, hemograma y prueba de hemoparásitos. Control: control en 15 días con resultados."
  },
  {
    "id": "C01",
    "tipo": "Control",
    "paciente": "Canino · Bulldog francés · 6 años · Macho · 14,8 kg",
    "texto": "Canino, Bulldog francés, 6 años, Macho, 14,8 kg. Motivo: control de otitis externa a los 7 días. Hallazgos: conducto sin secreción, leve eritema. Diagnóstico presuntivo: otitis externa en resolución. Tratamiento: continuar gotas óticas 7 días más. Control: control en 7 días."
  },
  {
    "id": "C02",
    "tipo": "Control",
    "paciente": "Canino · Mestizo · 1 año · Hembra · 15 kg",
    "texto": "Canino, Mestizo, 1 año, Hembra, 15 kg. Motivo: control posoperatorio de ovariohisterectomía, día 10. Hallazgos: herida seca, sin dehiscencia ni secreción. Diagnóstico presuntivo: cicatrización adecuada. Tratamiento: retiro de puntos. Control: alta."
  },
  {
    "id": "C03",
    "tipo": "Control",
    "paciente": "Felino · Doméstico · 2 años · Macho · 4,8 kg",
    "texto": "Felino, Doméstico, 2 años, Macho, 4,8 kg. Motivo: control posoperatorio de castración, día 7. Hallazgos: heridas escrotales cerradas, sin inflamación. Diagnóstico presuntivo: cicatrización adecuada. Tratamiento: sin medicación. Control: alta; control anual."
  },
  {
    "id": "C04",
    "tipo": "Control",
    "paciente": "Canino · Golden Retriever · 7 años · Hembra · 35,5 kg",
    "texto": "Canino, Golden Retriever, 7 años, Hembra, 35,5 kg. Motivo: control de peso. Hallazgos: CC 7/9; bajó de 38 a 35,5 kg en 6 semanas. Diagnóstico presuntivo: obesidad en reducción de peso. Tratamiento: continuar dieta de reducción y paseos diarios. Control: control en 1 mes."
  },
  {
    "id": "C05",
    "tipo": "Control",
    "paciente": "Canino · Cocker Spaniel · 9 años · Macho · 10 kg",
    "texto": "Canino, Cocker Spaniel, 9 años, Macho, 10 kg. Motivo: control de dermatitis alérgica. Hallazgos: prurito reducido, eritema axilar leve. Diagnóstico presuntivo: dermatitis alérgica en control. Tratamiento: oclacitinib 0,5 mg/kg VO c/24 h. Control: control en 30 días."
  },
  {
    "id": "C06",
    "tipo": "Control",
    "paciente": "Felino · Doméstico · 13 años · Hembra · 3,6 kg",
    "texto": "Felino, Doméstico, 13 años, Hembra, 3,6 kg. Motivo: control de enfermedad renal crónica. Hallazgos: peso estable, hidratación normal, creatinina 2,0 mg/dL. Diagnóstico presuntivo: enfermedad renal crónica estable, IRIS estadio 2. Tratamiento: continuar dieta renal. Control: perfil renal en 3 meses."
  },
  {
    "id": "C07",
    "tipo": "Control",
    "paciente": "Canino · Poodle · 10 años · Macho · 6 kg",
    "texto": "Canino, Poodle, 10 años, Macho, 6 kg. Motivo: control de gastroenteritis. Hallazgos: alerta, heces formadas, hidratado. Diagnóstico presuntivo: gastroenteritis resuelta. Tratamiento: reintroducir la dieta habitual en 3 días. Control: alta."
  },
  {
    "id": "C08",
    "tipo": "Control",
    "paciente": "Felino · Doméstico · 14 años · Macho · 3,2 kg",
    "texto": "Felino, Doméstico, 14 años, Macho, 3,2 kg. Motivo: control de hipertiroidismo, 3 semanas con metimazol. Hallazgos: FC 180 lpm, sin vómitos, T4 total dentro del rango. Diagnóstico presuntivo: hipertiroidismo controlado. Tratamiento: continuar metimazol 2,5 mg VO c/12 h. Control: T4 y perfil renal en 3 meses."
  },
  {
    "id": "G01",
    "tipo": "Medicina general",
    "paciente": "Canino · Beagle · 4 años · Macho · 12 kg",
    "texto": "Canino, Beagle, 4 años, Macho, 12 kg. Motivo: sacude la cabeza y se rasca la oreja derecha. Hallazgos: eritema y cerumen marrón en el conducto derecho, dolor. Diagnóstico presuntivo: otitis externa derecha. Tratamiento: limpieza ótica y gotas óticas con antibiótico y antimicótico c/12 h por 7 días. Control: control en 7 días."
  },
  {
    "id": "G02",
    "tipo": "Medicina general",
    "paciente": "Canino · Cocker Spaniel · 6 años · Hembra · 13 kg",
    "texto": "Canino, Cocker Spaniel, 6 años, Hembra, 13 kg. Motivo: otitis recurrente en ambos oídos. Hallazgos: secreción purulenta bilateral; citología con levaduras y cocos. Diagnóstico presuntivo: otitis externa bilateral mixta. Tratamiento: limpieza ótica y gotas con antimicótico y antibiótico c/12 h por 14 días. Control: control en 14 días."
  },
  {
    "id": "G03",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 3 años · Hembra · 4 kg",
    "texto": "Felino, Doméstico, 3 años, Hembra, 4 kg. Motivo: se rasca las orejas. Hallazgos: cerumen oscuro y ácaros en la otoscopia. Diagnóstico presuntivo: otocariasis (Otodectes cynotis). Tratamiento: limpieza ótica y selamectina tópica 6 mg/kg. Control: control en 30 días."
  },
  {
    "id": "G04",
    "tipo": "Medicina general",
    "paciente": "Canino · Mestizo · 9 años · Macho · 16 kg",
    "texto": "Canino, Mestizo, 9 años, Macho, 16 kg. Motivo: mal aliento y sarro. Hallazgos: sarro grado 3, gingivitis, dolor al masticar. Diagnóstico presuntivo: enfermedad periodontal grado 3. Tratamiento: analgesia y programación de profilaxis dental con extracciones. Control: cirugía en 1 semana."
  },
  {
    "id": "G05",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 8 años · Hembra · 4,5 kg",
    "texto": "Felino, Doméstico, 8 años, Hembra, 4,5 kg. Motivo: salivación y poco apetito. Hallazgos: gingivitis, sarro grado 2, halitosis. Diagnóstico presuntivo: enfermedad periodontal grado 2. Tratamiento: dieta dental y programación de profilaxis. Control: control en 15 días."
  },
  {
    "id": "G06",
    "tipo": "Medicina general",
    "paciente": "Canino · Boxer · 5 años · Hembra · 24 kg",
    "texto": "Canino, Boxer, 5 años, Hembra, 24 kg. Motivo: lesiones en la piel del abdomen. Hallazgos: pápulas, pústulas y collaretes; citología con cocos y neutrófilos. Diagnóstico presuntivo: pioderma superficial. Tratamiento: cefalexina 22 mg/kg VO c/12 h por 3 semanas y baños con clorhexidina. Control: control en 3 semanas."
  },
  {
    "id": "G07",
    "tipo": "Medicina general",
    "paciente": "Canino · West Highland White Terrier · 3 años · Macho · 8 kg",
    "texto": "Canino, West Highland White Terrier, 3 años, Macho, 8 kg. Motivo: prurito crónico y lamido de patas. Hallazgos: eritema axilar e interdigital, sin pulgas. Diagnóstico presuntivo: dermatitis atópica presuntiva. Tratamiento: oclacitinib 0,5 mg/kg VO c/12 h por 14 días y luego c/24 h. Control: control en 30 días."
  },
  {
    "id": "G08",
    "tipo": "Medicina general",
    "paciente": "Canino · Mestizo · 1 año · Hembra · 11 kg",
    "texto": "Canino, Mestizo, 1 año, Hembra, 11 kg. Motivo: prurito intenso y costras en las orejas. Hallazgos: costras en bordes de pabellones; reflejo pinnal-podal positivo. Diagnóstico presuntivo: sarna sarcóptica presuntiva. Tratamiento: isoxazolina oral según peso y tratamiento de los convivientes. Control: control en 4 semanas."
  },
  {
    "id": "G09",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 2 años · Macho · 3,9 kg",
    "texto": "Felino, Doméstico, 2 años, Macho, 3,9 kg. Motivo: pérdida de pelo en la cabeza. Hallazgos: alopecia circular con descamación, lámpara de Wood positiva. Diagnóstico presuntivo: dermatofitosis presunta, cultivo pendiente. Tratamiento: baños antifúngicos e itraconazol 5 mg/kg VO c/24 h. Control: control con el cultivo en 2 semanas."
  },
  {
    "id": "G10",
    "tipo": "Medicina general",
    "paciente": "Canino · Shih Tzu · 6 años · Macho · 7 kg",
    "texto": "Canino, Shih Tzu, 6 años, Macho, 7 kg. Motivo: ojo derecho lagrimeando y cerrado. Hallazgos: blefaroespasmo, fluoresceína positiva. Diagnóstico presuntivo: úlcera corneal superficial. Tratamiento: colirio antibiótico c/6 h, lubricante y collar isabelino. Control: control en 3 días."
  },
  {
    "id": "G11",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 5 meses · Hembra · 1,9 kg",
    "texto": "Felino, Doméstico, 5 meses, Hembra, 1,9 kg. Motivo: estornudos y lagrimeo. Hallazgos: secreción ocular y nasal mucopurulenta, T 39,4 °C. Diagnóstico presuntivo: complejo respiratorio felino presuntivo. Tratamiento: limpieza ocular, colirio antibiótico, nebulizaciones y apoyo nutricional. Control: control en 5 días."
  },
  {
    "id": "G12",
    "tipo": "Medicina general",
    "paciente": "Canino · Mestizo · 2 años · Macho · 20 kg",
    "texto": "Canino, Mestizo, 2 años, Macho, 20 kg. Motivo: tos seca desde hace 4 días. Hallazgos: tos al palpar la tráquea, T 38,7 °C, auscultación normal. Diagnóstico presuntivo: traqueobronquitis infecciosa canina. Tratamiento: reposo, evitar el arnés y doxiciclina 5 mg/kg VO c/12 h por 10 días. Control: control en 7 días."
  },
  {
    "id": "G13",
    "tipo": "Medicina general",
    "paciente": "Canino · Pastor alemán · 10 años · Macho · 33 kg",
    "texto": "Canino, Pastor alemán, 10 años, Macho, 33 kg. Motivo: cojera de la pata trasera derecha. Hallazgos: dolor a la extensión de la cadera, atrofia muscular. Diagnóstico presuntivo: osteoartritis de cadera presuntiva. Tratamiento: meloxicam 0,1 mg/kg VO c/24 h por 10 días con alimento y radiografía. Control: control en 10 días."
  },
  {
    "id": "G14",
    "tipo": "Medicina general",
    "paciente": "Canino · Rottweiler · 3 años · Macho · 42 kg",
    "texto": "Canino, Rottweiler, 3 años, Macho, 42 kg. Motivo: cojera de la pata delantera izquierda tras caminata. Hallazgos: dolor e inflamación del carpo, sin crepitación. Diagnóstico presuntivo: esguince de carpo. Tratamiento: reposo 2 semanas y meloxicam 0,1 mg/kg VO c/24 h por 5 días. Control: control en 7 días."
  },
  {
    "id": "G15",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 4 años · Macho · 5,6 kg",
    "texto": "Felino, Doméstico, 4 años, Macho, 5,6 kg. Motivo: orina poco y con frecuencia. Hallazgos: hematuria, vejiga pequeña, no obstruido. Diagnóstico presuntivo: cistitis idiopática felina. Tratamiento: dieta húmeda, enriquecimiento ambiental y analgesia. Control: control en 5 días."
  },
  {
    "id": "G16",
    "tipo": "Medicina general",
    "paciente": "Canino · Yorkshire Terrier · 7 años · Hembra · 3,5 kg",
    "texto": "Canino, Yorkshire Terrier, 7 años, Hembra, 3,5 kg. Motivo: orina con frecuencia y con dolor. Hallazgos: dolor suprapúbico; orina con bacteriuria y piuria. Diagnóstico presuntivo: infección urinaria. Tratamiento: amoxicilina con ácido clavulánico 12,5 mg/kg VO c/12 h por 5 días y urocultivo. Control: control en 7 días."
  },
  {
    "id": "G17",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 11 años · Macho · 3,8 kg",
    "texto": "Felino, Doméstico, 11 años, Macho, 3,8 kg. Motivo: pierde peso y come mucho. Hallazgos: nódulo tiroideo palpable, FC 220 lpm, T4 total elevada. Diagnóstico presuntivo: hipertiroidismo. Tratamiento: metimazol 2,5 mg VO c/12 h. Control: T4 en 3 semanas."
  },
  {
    "id": "G18",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 13 años · Hembra · 3,6 kg",
    "texto": "Felino, Doméstico, 13 años, Hembra, 3,6 kg. Motivo: toma mucha agua y orina más. Hallazgos: deshidratación leve, creatinina 2,1 mg/dL, orina diluida. Diagnóstico presuntivo: enfermedad renal crónica, IRIS estadio 2. Tratamiento: dieta renal y agua fresca disponible. Control: perfil renal en 3 meses."
  },
  {
    "id": "G19",
    "tipo": "Medicina general",
    "paciente": "Canino · Cocker Spaniel · 8 años · Macho · 14 kg",
    "texto": "Canino, Cocker Spaniel, 8 años, Macho, 14 kg. Motivo: vómito y diarrea desde hace 2 días. Hallazgos: deshidratación leve (5 %), abdomen blando. Diagnóstico presuntivo: gastroenteritis aguda. Tratamiento: maropitant 1 mg/kg SC, fluidos SC, dieta blanda y probiótico. Control: control en 48 horas."
  },
  {
    "id": "G20",
    "tipo": "Medicina general",
    "paciente": "Canino · Mestizo · 3 años · Macho · 18 kg",
    "texto": "Canino, Mestizo, 3 años, Macho, 18 kg. Motivo: diarrea con moco y sangre fresca. Hallazgos: alerta, tenesmo, T 38,5 °C. Diagnóstico presuntivo: colitis aguda. Tratamiento: dieta de fácil digestión con fibra, probiótico y metronidazol 12 mg/kg VO c/12 h por 5 días. Control: control en 5 días."
  },
  {
    "id": "G21",
    "tipo": "Medicina general",
    "paciente": "Felino · Angora · 1 año · Hembra · 3,2 kg",
    "texto": "Felino, Angora, 1 año, Hembra, 3,2 kg. Motivo: vómitos ocasionales con pelo. Hallazgos: pelaje largo con nudos, abdomen blando. Diagnóstico presuntivo: tricobezoares leves. Tratamiento: cepillado diario y pasta laxante. Control: control en 2 semanas."
  },
  {
    "id": "G22",
    "tipo": "Medicina general",
    "paciente": "Canino · Labrador · 4 años · Macho · 41 kg",
    "texto": "Canino, Labrador, 4 años, Macho, 41 kg. Motivo: aumento de peso. Hallazgos: CC 8/9, se cansa al ejercicio. Diagnóstico presuntivo: obesidad. Tratamiento: dieta de reducción de peso y caminatas diarias. Control: control de peso en 15 días."
  },
  {
    "id": "G23",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 6 años · Macho · 7,2 kg",
    "texto": "Felino, Doméstico, 6 años, Macho, 7,2 kg. Motivo: aumento de peso. Hallazgos: CC 8/9, abdomen péndulo. Diagnóstico presuntivo: obesidad. Tratamiento: dieta de reducción, comida fraccionada y juego diario. Control: control en 1 mes."
  },
  {
    "id": "G24",
    "tipo": "Medicina general",
    "paciente": "Canino · Poodle · 6 años · Macho · 7 kg",
    "texto": "Canino, Poodle, 6 años, Macho, 7 kg. Motivo: se arrastra y se lame el ano. Hallazgos: sacos anales distendidos con secreción espesa. Diagnóstico presuntivo: impactación de sacos anales. Tratamiento: vaciado manual y aumento de fibra en la dieta. Control: control en 2 semanas."
  },
  {
    "id": "G25",
    "tipo": "Medicina general",
    "paciente": "Canino · Labrador · 8 años · Macho · 31 kg",
    "texto": "Canino, Labrador, 8 años, Macho, 31 kg. Motivo: bulto en el tórax. Hallazgos: masa de 4 cm, móvil e indolora; citología con adipocitos. Diagnóstico presuntivo: lipoma presuntivo. Tratamiento: observación sin cirugía. Control: medir la masa cada 3 meses."
  },
  {
    "id": "G26",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 3 años · Macho · 4,2 kg",
    "texto": "Felino, Doméstico, 3 años, Macho, 4,2 kg. Motivo: hinchazón en la cola. Hallazgos: absceso fluctuante y doloroso en la base de la cola, T 39,8 °C. Diagnóstico presuntivo: absceso por mordedura. Tratamiento: drenaje, lavado, amoxicilina con ácido clavulánico 12,5 mg/kg VO c/12 h por 7 días y analgesia. Control: control en 3 días."
  },
  {
    "id": "G27",
    "tipo": "Medicina general",
    "paciente": "Canino · Beagle · 4 años · Hembra · 11 kg",
    "texto": "Canino, Beagle, 4 años, Hembra, 11 kg. Motivo: mordedura de otro perro. Hallazgos: heridas puntiformes en el cuello, dolor. Diagnóstico presuntivo: heridas por mordedura. Tratamiento: tricotomía, desbridamiento, amoxicilina con ácido clavulánico 12,5 mg/kg VO c/12 h por 7 días y analgesia. Control: control en 48 horas."
  },
  {
    "id": "G28",
    "tipo": "Medicina general",
    "paciente": "Felino · Doméstico · 9 años · Macho · 5,5 kg",
    "texto": "Felino, Doméstico, 9 años, Macho, 5,5 kg. Motivo: no defeca hace 3 días. Hallazgos: heces duras palpables en el colon, deshidratación leve. Diagnóstico presuntivo: estreñimiento. Tratamiento: enema tibio, lactulosa 0,5 mL/kg VO c/12 h y dieta con fibra. Control: control en 1 semana."
  },
  {
    "id": "G29",
    "tipo": "Medicina general",
    "paciente": "Canino · Golden Retriever · 5 años · Hembra · 30 kg",
    "texto": "Canino, Golden Retriever, 5 años, Hembra, 30 kg. Motivo: lesión húmeda en la cadera. Hallazgos: área eritematosa y exudativa de 5 cm, dolorosa. Diagnóstico presuntivo: dermatitis húmeda aguda. Tratamiento: tricotomía, limpieza con clorhexidina, tratamiento tópico y collar isabelino. Control: control en 5 días."
  },
  {
    "id": "G30",
    "tipo": "Medicina general",
    "paciente": "Canino · Mestizo · 12 años · Hembra · 12 kg",
    "texto": "Canino, Mestizo, 12 años, Hembra, 12 kg. Motivo: tos nocturna e intolerancia al ejercicio. Hallazgos: soplo sistólico grado 4/6 mitral, frecuencia respiratoria 36/min. Diagnóstico presuntivo: valvulopatía mitral presuntiva. Tratamiento: radiografía de tórax y ecocardiograma antes de iniciar tratamiento. Control: control con resultados en 1 semana."
  },
  {
    "id": "U01",
    "tipo": "Urgencia",
    "paciente": "Canino · Mestizo · 3 meses · Macho · 4 kg",
    "texto": "Canino, Mestizo, 3 meses, Macho, 4 kg. Motivo: vómito y diarrea con sangre desde hace 2 días. Hallazgos: letárgico, deshidratación 8 %, T 39,8 °C, test rápido de parvovirus positivo, sin vacunas. Diagnóstico presuntivo: parvovirosis canina. Tratamiento: hospitalización, Ringer lactato IV, maropitant 1 mg/kg SC y ampicilina 20 mg/kg IV c/8 h. Control: evaluación c/12 horas."
  },
  {
    "id": "U02",
    "tipo": "Urgencia",
    "paciente": "Felino · Doméstico · 3 años · Macho · 5,4 kg",
    "texto": "Felino, Doméstico, 3 años, Macho, 5,4 kg. Motivo: no orina hace 24 horas y maúlla. Hallazgos: vejiga distendida y dolorosa, decaído. Diagnóstico presuntivo: obstrucción uretral. Tratamiento: analgesia, sondaje uretral, fluidoterapia IV y sonda por 24 horas. Control: creatinina y potasio en 12 horas."
  },
  {
    "id": "U03",
    "tipo": "Urgencia",
    "paciente": "Canino · Bulldog inglés · 4 años · Macho · 25 kg",
    "texto": "Canino, Bulldog inglés, 4 años, Macho, 25 kg. Motivo: colapso tras paseo al mediodía. Hallazgos: jadeo intenso, T 41,5 °C, mucosas congestivas, desorientado. Diagnóstico presuntivo: golpe de calor. Tratamiento: enfriamiento activo hasta 39,5 °C, Ringer lactato IV y oxígeno. Control: hospitalización 24 horas con perfil renal y hepático."
  },
  {
    "id": "U04",
    "tipo": "Urgencia",
    "paciente": "Canino · Mestizo · 2 años · Hembra · 14 kg",
    "texto": "Canino, Mestizo, 2 años, Hembra, 14 kg. Motivo: atropello hace 1 hora. Hallazgos: cojera severa de pata trasera izquierda, deformidad en la tibia, taquicardia. Diagnóstico presuntivo: fractura cerrada de tibia, por confirmar con radiografía. Tratamiento: analgesia opioide, fluidoterapia IV e inmovilización con férula. Control: derivar a cirugía ortopédica."
  },
  {
    "id": "Q01",
    "tipo": "Quirúrgico",
    "paciente": "Canino · Mestizo · 1 año · Hembra · 16 kg",
    "texto": "Canino, Mestizo, 1 año, Hembra, 16 kg. Motivo: ovariohisterectomía electiva. Hallazgos: sana, ASA I, T 38,5 °C. Diagnóstico presuntivo: ovariohisterectomía sin complicaciones. Tratamiento: acepromazina y morfina, propofol e isoflurano; meloxicam 0,1 mg/kg VO c/24 h por 3 días y collar isabelino. Control: retiro de puntos en 10 días."
  },
  {
    "id": "Q02",
    "tipo": "Quirúrgico",
    "paciente": "Felino · Doméstico · 8 meses · Macho · 3,4 kg",
    "texto": "Felino, Doméstico, 8 meses, Macho, 3,4 kg. Motivo: orquiectomía electiva. Hallazgos: sano, ASA I, T 38,6 °C. Diagnóstico presuntivo: orquiectomía sin complicaciones. Tratamiento: dexmedetomidina, ketamina y buprenorfina; analgesia posoperatoria. Control: control en 7 días."
  },
  {
    "id": "Q03",
    "tipo": "Quirúrgico",
    "paciente": "Canino · Cocker Spaniel · 9 años · Hembra · 12 kg",
    "texto": "Canino, Cocker Spaniel, 9 años, Hembra, 12 kg. Motivo: decaimiento y secreción vaginal purulenta. Hallazgos: T 39,6 °C, leucocitosis, útero distendido en la ecografía. Diagnóstico presuntivo: piometra abierta. Tratamiento: fluidoterapia, amoxicilina con ácido clavulánico 12,5 mg/kg c/12 h y ovariohisterectomía de emergencia. Control: control en 10 días."
  },
  {
    "id": "Q04",
    "tipo": "Quirúrgico",
    "paciente": "Canino · Yorkshire Terrier · 9 años · Macho · 4,2 kg",
    "texto": "Canino, Yorkshire Terrier, 9 años, Macho, 4,2 kg. Motivo: profilaxis dental programada. Hallazgos: sarro grado 3, movilidad de incisivos. Diagnóstico presuntivo: enfermedad periodontal grado 3. Tratamiento: destartraje, pulido y extracción de 4 piezas bajo anestesia general; meloxicam 0,1 mg/kg VO c/24 h por 3 días y dieta blanda. Control: control en 10 días."
  }
]

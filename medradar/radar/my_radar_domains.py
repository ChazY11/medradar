"""MY-RADAR-001B technology-domain extension from MY-RADAR-001A (additive)."""

EXTRA_TECH_DOMAINS = [
  {
    "id": "medical_imaging",
    "label": "医学影像",
    "keywords": [
      "CT",
      "MRI",
      "X-ray",
      "医学影像",
      "计算机断层",
      "computed tomography",
      "磁共振",
      "magnetic resonance",
      "X线",
      "C-arm",
      "影像AI",
      "影像组学",
      "radiology AI"
    ],
    "children": [
      {
        "id": "medical_imaging__ct",
        "label": "CT",
        "keywords": [
          "CT",
          "计算机断层",
          "computed tomography"
        ]
      },
      {
        "id": "medical_imaging__mri",
        "label": "MRI",
        "keywords": [
          "MRI",
          "磁共振",
          "magnetic resonance"
        ]
      },
      {
        "id": "medical_imaging__xray",
        "label": "X-ray",
        "keywords": [
          "X-ray",
          "X线",
          "C-arm"
        ]
      },
      {
        "id": "medical_imaging__imaging_ai",
        "label": "影像AI",
        "keywords": [
          "影像AI",
          "Imaging AI",
          "影像组学",
          "radiology AI"
        ]
      }
    ]
  },
  {
    "id": "endoscopy_minimally_invasive",
    "label": "内窥镜与微创外科",
    "keywords": [
      "内镜",
      "内窥镜",
      "微创外科",
      "腹腔镜",
      "laparoscopy",
      "laparoscopic",
      "endoscope",
      "腔镜器械",
      "endoscopic instruments"
    ],
    "children": [
      {
        "id": "endoscopy_minimally_invasive__laparoscopy",
        "label": "腹腔镜",
        "keywords": [
          "腹腔镜",
          "Laparoscopy",
          "laparoscopy",
          "laparoscopic"
        ]
      },
      {
        "id": "endoscopy_minimally_invasive__endoscope",
        "label": "内镜",
        "keywords": [
          "内镜",
          "Endoscope",
          "内窥镜",
          "endoscope"
        ]
      },
      {
        "id": "endoscopy_minimally_invasive__endosurgical_instruments",
        "label": "内镜手术器械",
        "keywords": [
          "内镜手术器械",
          "Endoscopic Instruments",
          "腔镜器械",
          "endoscopic instruments"
        ]
      }
    ]
  },
  {
    "id": "surgical_robotics",
    "label": "手术机器人",
    "keywords": [
      "手术机器人",
      "机器人辅助手术",
      "robotic surgery",
      "Hugo",
      "da Vinci",
      "robotic system",
      "机器人器械",
      "wristed instrument",
      "器械臂",
      "手术机器人控制台",
      "机器人控制台",
      "surgeon console",
      "robot console",
      "robotic console",
      "机械臂",
      "自由度",
      "motion control",
      "驱动"
    ],
    "children": [
      {
        "id": "surgical_robotics__robotic_platform",
        "label": "机器人平台",
        "keywords": [
          "机器人平台",
          "Robotic Platform",
          "Hugo",
          "da Vinci",
          "手术机器人",
          "robotic system"
        ]
      },
      {
        "id": "surgical_robotics__robotic_instruments",
        "label": "机器人器械",
        "keywords": [
          "机器人器械",
          "Robotic Instruments",
          "wristed instrument",
          "器械臂"
        ]
      },
      {
        "id": "surgical_robotics__console",
        "label": "控制台/人机交互",
        "keywords": [
          "控制台/人机交互",
          "Console & HMI",
          "手术机器人控制台",
          "机器人控制台",
          "surgeon console",
          "robot console",
          "robotic console"
        ]
      },
      {
        "id": "surgical_robotics__motion_control",
        "label": "运动控制/驱动",
        "keywords": [
          "运动控制/驱动",
          "Motion Control",
          "机械臂",
          "自由度",
          "motion control",
          "驱动"
        ]
      }
    ]
  },
  {
    "id": "infusion_life_support",
    "label": "输注与生命支持",
    "keywords": [
      "输注",
      "生命支持",
      "infusion",
      "输注泵",
      "infusion pump",
      "输液泵",
      "注射泵",
      "syringe pump",
      "ECMO",
      "体外循环",
      "氧疗",
      "oxygen therapy",
      "高流量氧"
    ],
    "children": [
      {
        "id": "infusion_life_support__infusion_pump",
        "label": "输注泵",
        "keywords": [
          "输注泵",
          "Infusion Pump",
          "infusion pump",
          "输液泵"
        ]
      },
      {
        "id": "infusion_life_support__syringe_pump",
        "label": "注射泵",
        "keywords": [
          "注射泵",
          "Syringe Pump",
          "syringe pump"
        ]
      },
      {
        "id": "infusion_life_support__ecmo",
        "label": "ECMO/体外循环",
        "keywords": [
          "ECMO/体外循环",
          "ECMO & Perfusion",
          "ECMO",
          "体外循环"
        ]
      },
      {
        "id": "infusion_life_support__oxygen_therapy",
        "label": "氧疗",
        "keywords": [
          "氧疗",
          "Oxygen Therapy",
          "oxygen therapy",
          "高流量氧"
        ]
      }
    ]
  },
  {
    "id": "emergency_defibrillation",
    "label": "急救与除颤",
    "keywords": [
      "急救",
      "除颤",
      "AED",
      "defibrillator",
      "心肺复苏",
      "CPR",
      "按压",
      "急救监护",
      "emergency monitor"
    ],
    "children": [
      {
        "id": "emergency_defibrillation__defibrillator",
        "label": "除颤仪",
        "keywords": [
          "除颤仪",
          "Defibrillator",
          "除颤",
          "defibrillator",
          "AED"
        ]
      },
      {
        "id": "emergency_defibrillation__cpr",
        "label": "心肺复苏",
        "keywords": [
          "心肺复苏",
          "CPR",
          "按压"
        ]
      },
      {
        "id": "emergency_defibrillation__emergency_monitor",
        "label": "急救监护",
        "keywords": [
          "急救监护",
          "Emergency Monitoring",
          "emergency monitor"
        ]
      }
    ]
  },
  {
    "id": "medical_software_ai",
    "label": "医疗软件与人工智能",
    "keywords": [
      "AI",
      "人工智能",
      "algorithm",
      "算法",
      "SaMD",
      "AI软件",
      "人工智能医疗器械",
      "机器学习",
      "临床决策支持",
      "CDSS",
      "decision support",
      "网络安全",
      "cybersecurity",
      "SBOM"
    ],
    "children": [
      {
        "id": "medical_software_ai__algorithm",
        "label": "算法",
        "keywords": [
          "算法",
          "Algorithm",
          "algorithm"
        ]
      },
      {
        "id": "medical_software_ai__ai_samd",
        "label": "AI/软件医疗器械",
        "keywords": [
          "AI/软件医疗器械",
          "AI/ML SaMD",
          "SaMD",
          "AI软件",
          "人工智能医疗器械",
          "机器学习"
        ]
      },
      {
        "id": "medical_software_ai__clinical_dss",
        "label": "临床决策支持",
        "keywords": [
          "临床决策支持",
          "Clinical Decision Support",
          "CDSS",
          "decision support"
        ]
      },
      {
        "id": "medical_software_ai__cybersecurity",
        "label": "医疗网络安全",
        "keywords": [
          "医疗网络安全",
          "Healthcare Cybersecurity",
          "网络安全",
          "cybersecurity",
          "SBOM"
        ]
      }
    ]
  },
  {
    "id": "rehabilitation_home",
    "label": "康复与家庭医疗",
    "keywords": [
      "康复",
      "家庭医疗",
      "home care",
      "康复机器人",
      "rehabilitation robot",
      "外骨骼",
      "家庭呼吸机",
      "home ventilator",
      "睡眠",
      "CPAP",
      "呼吸暂停"
    ],
    "children": [
      {
        "id": "rehabilitation_home__rehab_robot",
        "label": "康复机器人",
        "keywords": [
          "康复机器人",
          "Rehabilitation Robotics",
          "rehabilitation robot",
          "外骨骼"
        ]
      },
      {
        "id": "rehabilitation_home__home_ventilator",
        "label": "家庭呼吸机",
        "keywords": [
          "家庭呼吸机",
          "Home Ventilator",
          "home ventilator"
        ]
      },
      {
        "id": "rehabilitation_home__sleep",
        "label": "睡眠治疗/CPAP",
        "keywords": [
          "睡眠治疗/CPAP",
          "Sleep Therapy",
          "睡眠",
          "CPAP",
          "呼吸暂停"
        ]
      }
    ]
  },
  {
    "id": "materials_implants",
    "label": "医疗材料与植入物",
    "keywords": [
      "植入物",
      "implant",
      "biomaterial",
      "植入",
      "生物材料",
      "可降解",
      "涂层",
      "可吸收",
      "可降解镁",
      "bioabsorbable"
    ],
    "children": [
      {
        "id": "materials_implants__implant",
        "label": "植入物",
        "keywords": [
          "植入物",
          "Implants",
          "implant",
          "植入"
        ]
      },
      {
        "id": "materials_implants__biomaterial",
        "label": "生物材料",
        "keywords": [
          "生物材料",
          "Biomaterials",
          "可降解",
          "biomaterial",
          "涂层"
        ]
      },
      {
        "id": "materials_implants__bioabsorbable",
        "label": "可吸收材料",
        "keywords": [
          "可吸收材料",
          "Bioabsorbable",
          "可吸收",
          "可降解镁",
          "bioabsorbable"
        ]
      }
    ]
  }
]

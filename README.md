# Thermodynamic Cycle Simulator

[![tests](https://github.com/kahyalar23/thermo-simulator/actions/workflows/tests.yml/badge.svg)](https://github.com/kahyalar23/thermo-simulator/actions/workflows/tests.yml)

Carnot, Brayton (gas turbine) ve Rankine (buhar santrali) çevrimlerini hesaplayan, T-s ve P-v
diyagramlarını gerçek proses eğrileriyle çizen Python aracı.

## Özellikler

| Çevrim | Model | Gerçekçi ayrıntılar |
|---|---|---|
| **Carnot** | İdeal gaz, kapalı sistem | 4 durum noktası tutarlı basınçlarla; genişleme/sıkıştırma işleri |
| **Brayton** | Soğuk hava standardı (sabit cp) | Kompresör ve türbin izentropik verimleri, **rejeneratör**, geri iş oranı, entropi üretimi |
| **Rankine** | Gerçek su/buhar (CoolProp, IAPWS-95) | Türbin ve pompa verimleri, doyma eğrisi, türbin çıkış kuruluğu uyarısı (x < 0,88), buhar tüketimi (kg/kWh) |

Gazlar: `air`, `argon`, `helium`, `nitrogen`, `co2` (Çengel & Boles, Tablo A-2a).

## Kurulum ve kullanım

```bash
pip install -r requirements.txt

python main.py --cycle all --compare                     # üç çevrim + karşılaştırma
python main.py --cycle brayton --pr 8 --T_max 1300 --eta_c 0.80 --eta_t 0.85 --regen 0.8
python main.py --cycle rankine --p_high 3 --p_low 0.075 --T_sh 350 --eta_t 0.87
python main.py --cycle carnot --T_hot 900 --T_cold 300 --gas argon
```

Şekiller `output/` klasörüne kaydedilir. Windows'ta `thermo-simulator.bat` menüsü de kullanılabilir.

Python içinden:

```python
from cycles import BraytonCycle
b = BraytonCycle(T_inlet=300, T_max=1300, pressure_ratio=8, eta_comp=0.8, eta_turb=0.85, regenerator=0.8)
print(b.eta_th, b.results["back_work_ratio"])
```

## Doğrulama

`pytest` testleri sonuçları kapalı form ifadeler ve ders kitabı örnekleriyle karşılaştırır:

* Carnot: η = 1 − T_C/T_H, birinci yasa, izentropik basınç oranı, ideal gaz denklemi, kapalı çevrim
* Brayton: η = 1 − r_p^−(k−1)/k, ideal rejeneratörlü η = 1 − (T₁/T₃)·r_p^(k−1)/k, Çengel Örnek 9-6
* Rankine: Çengel Örnek 10-1 (3 MPa, 350 °C, 75 kPa → η = %26,0, x₄ = 0,886), birinci yasa

## Proje yapısı

```
cycles/   gas.py (ideal gaz) · carnot.py · brayton.py · rankine.py
utils/    plots.py (T-s, P-v, karşılaştırma)
tests/    test_cycles.py
main.py   komut satırı arayüzü
```

## Sınırlar

Brayton ve Carnot sabit özgül ısılı ideal gaz varsayar; yüksek sıcaklıklarda (>1000 K) değişken cp ile
sonuçlar birkaç puan farklı çıkabilir. Rankine için ara ısıtma (reheat) ve ara buhar alma (regeneration)
henüz yoktur.

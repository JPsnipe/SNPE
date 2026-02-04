# SCIRA Measurements Reference
## Snipe Class International Racing Association - Official Dimensions

This document defines the official measurements used in Snipe Sail Studio for SCIRA compliance.
All values are derived from the **SCIRA Class Rules 2025** and **Measurement Handbook**.

---

## 1. Coordinate System Definition

### Boat Global Coordinates (Origin: MDP at deck level)

| Axis | Direction | Positive | Notes |
|------|-----------|----------|-------|
| **X** | Longitudinal | +Aft (toward stern) | -Forward (toward bow) |
| **Y** | Transverse | +Starboard | -Port |
| **Z** | Vertical | +Up from deck | 0 = MDP deck level |

### Key Reference Points

| Point | Abbreviation | Coordinates (mm) | Description |
|-------|--------------|------------------|-------------|
| **Mast Datum Point** | MDP | (0, 0, 0) | Origin - where mast intersects sheer line at deck |
| **Bow Stemhead** | - | (-1850, 0, 450) | Forestay deck attachment |
| **Mast Step** | - | (0, 0, -150) | Mast base on hull bottom |

---

## 2. Mast Geometry (SCIRA Rule 6)

### Black Bands

The black bands define the legal sail area boundaries on the mast.

| Band | Height from MDP (mm) | Tolerance | Purpose |
|------|---------------------|-----------|---------|
| **Upper Black Band** | 6112 max | ±5mm | Mainsail headboard cannot exceed |
| **Lower Black Band** | 410 min | ±5mm | Minimum tack position above MDP |
| **Band Gap** | 5112 max | - | Maximum luff length allowed |

### Mast Dimensions

| Parameter | Value (mm) | SCIRA Reference |
|-----------|-----------|-----------------|
| Mast Length (typical) | 6500 | Manufacturer spec |
| Mast Diameter | 75 | Standard aluminum section |
| Mast Position from Bow | 1900 | Rule 3(a) |

### Boom Position

| Parameter | Value (mm) | Notes |
|-----------|-----------|-------|
| Gooseneck Height | ~410 | At lower black band |
| Boom Length | ~2800 | Accommodates foot length |

---

## 3. Forestay Geometry

### Forestay Attachment Points

| Point | Position (mm) | Notes |
|-------|---------------|-------|
| **Deck Point (Stemhead)** | X=-1850, Y=0, Z=450 | Bow fitting at sheer |
| **Hound (Mast Attachment)** | Z=4500 from MDP | Standard hound position |

### Forestay Line Definition

```
Forestay Vector = Hound_Position - Deck_Point
Forestay Unit = normalize(Forestay Vector)

Deck:  (-1850, 0, 450)
Hound: (0, 0, 4500)  [without rake]
```

**Critical**: The jib luff (gratil) must lie exactly on this line when "hanked on" (relingado).

---

## 4. Hull Dimensions (SCIRA Rule 3)

| Parameter | Value | Imperial | Notes |
|-----------|-------|----------|-------|
| **LOA (Length Overall)** | 4720 mm | 15'6" | Rule 3(a) |
| **Beam (Maximum)** | 1520 mm | 5'0" | Rule 3(b) |
| **Freeboard (Bow)** | 450 mm | - | Sheer at stem |
| **Freeboard (Mid)** | 300 mm | - | Sheer at mast |
| **Freeboard (Stern)** | 350 mm | - | Sheer at transom |
| **Draft (CB Up)** | 150 mm | - | Centerboard retracted |

---

## 5. Mainsail Dimensions (SCIRA Rule 11)

### Principal Dimensions

| Measurement | Maximum (mm) | Tolerance | Code |
|-------------|-------------|-----------|------|
| **Luff Length** | 6477 | ±5mm | - |
| **Foot Length** | 2743 | ±5mm | - |
| **Leech Length** | 7010 | ±5mm | - |

### Girth Measurements (Perpendicular to Luff)

Girths are measured as **arc length along the sail surface**, NOT straight-line chord.

| Girth | Height from Head | Maximum (mm) | Code |
|-------|------------------|--------------|------|
| **MGT** (Top) | 0% | 185 | At head |
| **MGU** (Upper) | 25% | 1035 | 1/4 from head |
| **MGM** (Middle) | 50% | 1800 | 1/2 from head |
| **MGL** (Lower) | 75% | 2400 | 3/4 from head |

### Battens

| Parameter | Value | Notes |
|-----------|-------|-------|
| Maximum Count | 3 | Rule 11 |
| Maximum Length | 762 mm (30") | Each batten |

---

## 6. Jib Dimensions (SCIRA Rule 12)

### Principal Dimensions

| Measurement | Maximum (mm) | Tolerance | Code |
|-------------|-------------|-----------|------|
| **Luff Length** | 4115 | ±5mm | - |
| **Foot Length** | 1829 | ±5mm | - |
| **Leech Length** | 3962 | ±5mm | - |

### Girth Measurements

| Girth | Height from Foot | Maximum (mm) | Code |
|-------|------------------|--------------|------|
| **JGU** (Upper) | 75% | 1200 | 3/4 from foot |
| **JGM** (Middle) | 50% | 1500 | 1/2 from foot |

---

## 7. Sail Corner Positions (Puños)

### Mainsail Corners

| Corner (Spanish) | English | Position Definition |
|-----------------|---------|---------------------|
| **Puño de Amura (Tack)** | Tack | On mast at lower_band + vertical_offset |
| **Puño de Driza (Head)** | Head | On mast at tack_height + luff_length |
| **Puño de Escota (Clew)** | Clew | Boom end, foot_length from tack |

### Jib Corners

| Corner (Spanish) | English | Position Definition |
|-----------------|---------|---------------------|
| **Puño de Amura (Tack)** | Tack | Forestay deck point (-1850, 0, 450) |
| **Puño de Driza (Head)** | Head | luff_length along forestay from tack |
| **Puño de Escota (Clew)** | Clew | foot_length aft from tack (horizontal) |

---

## 8. Implementation Constants

### snipe_geometry.py - RigParameters Defaults

```python
@dataclass
class RigParameters:
    mast_rake: float = 0.0                    # Degrees aft from vertical
    mast_deck_pivot: Tuple = (0.0, 0.0, 0.0)  # MDP at deck level (origin)
    mast_length: float = 6500.0               # mm
    mast_diameter: float = 75.0               # mm
    forestay_deck_point: Tuple = (-1850.0, 0.0, 450.0)  # Bow stemhead
    forestay_mast_height: float = 4500.0      # mm - hound from MDP
    lower_band_height: float = 1000.0         # mm from MDP
    upper_band_height: float = 6112.0         # mm from MDP
```

### scira_rules.py - SCIRAConstants

```python
# Mast Black Bands (2025 SCIRA Rules - Rule 6)
UPPER_BAND_MDP_MAX: float = 6112.0    # mm - Upper band max height from MDP
LOWER_BAND_MDP_MIN: float = 410.0     # mm - Lower band min height from MDP
MAST_BAND_GAP_MAX: float = 5112.0     # mm - Max distance between bands

# Hull Positioning
HULL_LOA: float = 4720.0              # mm - Length Overall
MAST_FROM_BOW: float = 1900.0         # mm - Mast position from bow
FORESTAY_FROM_BOW: float = 50.0       # mm - Stemhead fitting ~50mm aft of bow tip
```

---

## 9. Geometric Constraints

### Jib Luff-Forestay Collinearity

The jib is "hanked on" (relingado) to the forestay. This means:

1. **Luff Edge (Column 0 of mesh)** must lie exactly on the forestay line
2. **Rotation Axis** for sheeting is the forestay vector, NOT vertical
3. **Pivot Point** for rotation is the jib tack (forestay deck point)

```
Forestay Vector = (1850, 0, 4050)  // Deck to Hound (without rake)
||Forestay|| ≈ 4452 mm

Jib Head Position = Tack + (luff_length / ||Forestay||) * Forestay_Vector
```

### Mainsail Luff-Mast Collinearity

The mainsail luff follows the mast centerline:

1. **Luff Edge** runs from tack to head along mast
2. **With Rake**: positions rotate about Y-axis at MDP
3. **Tack Height** = lower_band_height + mast_vertical_offset

---

## 10. Measurement Tolerance

Per SCIRA rules, all measurements have a **±5mm tolerance**:

- Values **exceeding maximum** = ERROR (illegal)
- Values **within 5mm of maximum** = WARNING (legal but marginal)
- Values **more than 5mm under maximum** = OK

---

## 11. Document References

| Document | Description |
|----------|-------------|
| SNI_CR_2026-01-15.pdf | SCIRA Class Rules (Jan 2026) |
| Handbook-25-A4-plain-MR.pdf | 2025 Measurement Handbook |
| sails measurement instructions 2011.pdf | Official measurement methodology |
| 2011_main.pdf | Mainsail dimension diagrams |
| jib_11final_3.pdf | Jib dimension diagrams |
| MDS2019-07.pdf | Measurement Data Sheet form |

---

*Document Version: 1.0*
*Last Updated: 2026-02-02*
*Source: SCIRA Class Rules 2025, Measurement Handbook 2025*

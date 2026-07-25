import math

def calculate_cvt(h_active, v_active, refresh_rate, reduced='none', interlaced=False, margins=False):
    """
    Calculates video timings based on the VESA Coordinated Video Timings (CVT) standard.
    
    Parameters:
        h_active (int): Active horizontal pixels
        v_active (int): Active vertical lines
        refresh_rate (float): Refresh rate in Hz
        reduced (str): 'none', 'v1' (Reduced Blanking v1), or 'v2' (Reduced Blanking v2)
        interlaced (bool): Interlaced mode
        margins (bool): Include margins (borders)
        
    Returns:
        dict: Detailed timings dictionary containing pixel_clock (Hz), h_active, h_front_porch, 
              h_sync_width, h_back_porch, v_active, v_front_porch, v_sync_width, v_back_porch,
              h_sync_polarity, v_sync_polarity.
    """
    # Round horizontal active to multiple of 8 (character cell granularity)
    h_active_rnd = int(round(h_active / 8.0) * 8)
    v_active_rnd = int(v_active)
    
    if interlaced:
        v_active_rnd = v_active_rnd // 2
        v_field_rate = refresh_rate * 2.0
    else:
        v_field_rate = refresh_rate

    # Margins (1.8% of active size, rounded to nearest 8 pixels horizontally)
    h_margin = 0
    v_margin = 0
    if margins:
        h_margin = int(round((h_active_rnd * 0.018) / 8.0) * 8)
        v_margin = int(v_active_rnd * 0.018)
        
    h_active_total = h_active_rnd + 2 * h_margin
    v_active_total = v_active_rnd + 2 * v_margin

    # Constants
    CELL_GRAN = 8.0
    CLOCK_STEP = 0.25 # MHz
    
    if reduced == 'v1':
        # Reduced Blanking Version 1 (CVT-RB)
        h_blank = 160
        h_sync = 32
        h_front_porch = 8
        h_back_porch = h_blank - h_sync - h_front_porch # 120
        
        v_sync = 5
        v_front_porch = 3
        
        # Estimate horizontal period (microseconds)
        h_period_est = ((1000000.0 / v_field_rate) - 460.0) / v_active_total
        
        # Calculate vertical blanking
        v_blank = int(math.floor(460.0 / h_period_est)) + 1
        min_v_blank = v_sync + v_front_porch + 1 # 9
        if v_blank < min_v_blank:
            v_blank = min_v_blank
            
        v_back_porch = v_blank - v_sync - v_front_porch
        
        h_total = h_active_total + h_blank
        v_total = v_active_total + v_blank
        if interlaced:
            v_total = v_total * 2
            
        pixel_clock = (h_total * v_total * v_field_rate) / 1000.0 # in kHz
        # Align pixel clock to 250 kHz steps
        pixel_clock = round(pixel_clock / 250.0) * 250.0
        
        # CVT-RB uses +HSync / -VSync polarities
        h_sync_polarity = True
        v_sync_polarity = False
        
    elif reduced == 'v2':
        # Reduced Blanking Version 2 (CVT-RBv2 / VESA-2013-3)
        h_blank = 80
        h_sync = 32
        h_front_porch = 8
        h_back_porch = h_blank - h_sync - h_front_porch # 40
        
        v_sync = 8
        v_back_porch = 6
        
        # V_BLANK time = 460us
        # H period calculation: v2 uses a slightly different iterative estimation
        h_period_est = ((1000000.0 / v_field_rate) - 460.0) / v_active_total
        v_blank = int(math.floor(460.0 / h_period_est)) + 1
        
        min_v_blank = v_sync + v_back_porch + 1 # 15
        if v_blank < min_v_blank:
            v_blank = min_v_blank
            
        v_front_porch = v_blank - v_sync - v_back_porch
        
        h_total = h_active_total + h_blank
        v_total = v_active_total + v_blank
        if interlaced:
            v_total = v_total * 2
            
        pixel_clock = (h_total * v_total * v_field_rate) / 1000.0 # kHz
        # CVT v2 uses 1 kHz pixel clock granularity
        pixel_clock = round(pixel_clock)
        
        h_sync_polarity = True
        v_sync_polarity = False
        
    else:
        # Standard CVT (CRT timings)
        # VESA constants
        C_PRIME = 30.0
        M_PRIME = 300.0
        # Calculate horizontal period estimate
        h_period_est = ((1000000.0 / v_field_rate) - 550.0) / (v_active_total + v_margin + 3.0)
        
        # Calculate vertical blanking
        v_sync = 4 # Default for 4:3. In real CVT, depends on aspect ratio. Let's stick to 4.
        v_front_porch = 3
        v_blank = int(math.floor(550.0 / h_period_est)) + 1
        min_v_blank = v_sync + v_front_porch + 1 # 8
        if v_blank < min_v_blank:
            v_blank = min_v_blank
            
        v_back_porch = v_blank - v_sync - v_front_porch
        
        # Calculate ideal duty cycle
        ideal_duty_cycle = C_PRIME - (M_PRIME * h_period_est / 1000.0)
        if ideal_duty_cycle < 20.0:
            ideal_duty_cycle = 20.0
            
        # Calculate horizontal blanking
        h_blank = int(round((h_active_total * ideal_duty_cycle) / (100.0 - ideal_duty_cycle) / (2 * CELL_GRAN))) * (2 * int(CELL_GRAN))
        h_total = h_active_total + h_blank
        
        # Horizontal sync width (8% of h_total, rounded to character cell)
        h_sync = int(round((h_total * 0.08) / CELL_GRAN)) * int(CELL_GRAN)
        h_front_porch = h_blank // 2 - h_sync
        if h_front_porch < 0:
            h_front_porch = 8 # Safety fallback
        h_back_porch = h_blank - h_sync - h_front_porch
        
        v_total = v_active_total + v_blank
        if interlaced:
            v_total = v_total * 2
            
        pixel_clock = (h_total * v_total * v_field_rate) / 1000.0 # kHz
        pixel_clock = round(pixel_clock / 250.0) * 250.0 # Align to 250 kHz
        
        # Standard CVT uses -HSync / +VSync
        h_sync_polarity = False
        v_sync_polarity = True

    return {
        'pixel_clock': int(pixel_clock * 1000), # in Hz
        'h_active': h_active_total,
        'h_front_porch': h_front_porch,
        'h_sync_width': h_sync,
        'h_back_porch': h_back_porch,
        'v_active': v_active_total,
        'v_front_porch': v_front_porch,
        'v_sync_width': v_sync,
        'v_back_porch': v_back_porch,
        'h_sync_polarity': h_sync_polarity,
        'v_sync_polarity': v_sync_polarity,
        'interlaced': interlaced,
        'refresh_rate': refresh_rate
    }

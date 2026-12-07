"""Mirror the arcade timer and score on a SparkFun Qwiic OLED."""

from contextlib import closing
import logging
import sqlite3


OLED_MODELS = {
    'micro': 'QwiicMicroOled',
    '0.91': 'QwiicOledDisplay',
    '1.3': 'QwiicLargeOled',
}
DIGIT_WIDTH = 13
DIGIT_HEIGHT = 22
DIGIT_GAP = 2
COLON_WIDTH = 2
# Seven-segment strokes as (x, y, width, height) within each digit.
DIGIT_SEGMENTS = {
    'a': (2, 0, 9, 2), 'b': (11, 2, 2, 8), 'c': (11, 12, 2, 8),
    'd': (2, 20, 9, 2), 'e': (0, 12, 2, 8), 'f': (0, 2, 2, 8),
    'g': (2, 10, 9, 2),
}
DIGITS = ('abcdef', 'bc', 'abdeg', 'abcdg', 'bcfg',
          'acdfg', 'acdefg', 'abc', 'abcdefg', 'abcdfg')


def text_width(display, text):
    return len(text) * (display.get_font_width() + 1) - 1


def draw_centered(display, text, left, width, y):
    display.set_cursor(left + (width - text_width(display, text)) // 2, y)
    display.print(text)


def draw_column(display, label, value, left, width):
    display.set_font_type(0)
    draw_centered(display, label, left, width, 0)

    display.set_font_type(1)
    if text_width(display, value) > width:
        display.set_font_type(0)
        if text_width(display, value) > width:
            value = '...'
    y = (display.get_lcd_height() + 8 - display.get_font_height()) // 2
    draw_centered(display, value, left, width, y)


def draw_large_column(display, label, value, left, width):
    value_width = sum(COLON_WIDTH if character == ':' else DIGIT_WIDTH for character in value)
    value_width += (len(value) - 1) * DIGIT_GAP
    if '-' in value or value_width > width:
        draw_column(display, label, value, left, width)
        return

    display.set_font_type(0)
    draw_centered(display, label, left, width, 0)
    x = left + (width - value_width) // 2
    y = (display.get_lcd_height() + 8 - DIGIT_HEIGHT) // 2
    for character in value:
        if character == ':':
            display.rect_fill(x, y + 6, COLON_WIDTH, 2)
            display.rect_fill(x, y + 14, COLON_WIDTH, 2)
            x += COLON_WIDTH + DIGIT_GAP
        else:
            for segment in DIGITS[int(character)]:
                offset_x, offset_y, stroke_width, stroke_height = DIGIT_SEGMENTS[segment]
                display.rect_fill(x + offset_x, y + offset_y, stroke_width, stroke_height)
            x += DIGIT_WIDTH + DIGIT_GAP


def draw_scoreboard(display, phase, seconds, score):
    display.clear(display.PAGE)
    width = display.get_lcd_width() // 2
    minutes, remainder = divmod(seconds, 60)
    time = '--:--' if phase == 'error' else f'{minutes}:{remainder:02}'
    time_label = 'START' if phase == 'countdown' else 'TIME'
    score_label = {'finished': 'FINAL', 'error': 'ERROR'}.get(phase, 'SCORE')
    draw_large_column(display, time_label, time, 0, width)
    draw_large_column(display, score_label, f'{score:02}', width, width)
    display.display()


def run_oled(model, address, snapshot, stop):
    try:
        import qwiic_oled
        from qwiic_i2c import get_i2c_driver
    except ImportError:
        logging.warning('OLED unavailable. Install the project requirements in the arcade environment.')
        return

    try:
        # An explicit bus number gives the display its own SMBus file descriptor.
        driver = get_i2c_driver(iBus=1)
        if driver is None or driver.i2cbus is None:
            raise RuntimeError('Cannot open I2C bus 1')
        with closing(driver.i2cbus):
            display = getattr(qwiic_oled, OLED_MODELS[model])(address=address, i2c_driver=driver)
            if not driver.is_device_connected(display.address):
                raise RuntimeError(f'Display did not respond at {display.address:#04x}')
            display.begin()
            if model == '0.91':
                display.clear(display.PAGE)
                display.flip_vertical(True)
                display.flip_horizontal(True)

            previous = None
            while not stop.is_set():
                try:
                    state = snapshot()
                except sqlite3.Error:
                    # Keep retrying if score storage is temporarily unavailable.
                    pass
                else:
                    failed = state['sensor_error'] or state['motor_error']
                    frame = ('error' if failed else state['phase'], state['seconds'], state['score'])
                    if frame != previous:
                        draw_scoreboard(display, *frame)
                        previous = frame
                stop.wait(0.1)
    except (OSError, RuntimeError) as exc:
        logging.warning('OLED unavailable (%s). Check its model, I2C address, and Qwiic cable.', exc)

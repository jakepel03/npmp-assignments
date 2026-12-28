"""Small shared file writers. The model and scoring code are independent of plotting."""
import csv

from PIL import Image, ImageDraw, ImageFont


def save(path, rows):
    """Include optional columns even when the first row has no errors."""
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def plot(path, title, xlabel, xs, series):
    """Plot fractions on a common percentage scale. None means unmeasured."""
    image = Image.new("RGB", (1100, 620), "white")
    draw = ImageDraw.Draw(image)
    ink = "#192f47"
    font = ImageFont.load_default(size=20)
    draw.text((80, 24), title, ink, font=ImageFont.load_default(size=31))

    def x_position(x):
        return 90 + 950 * (x - xs[0]) / max(1, xs[-1] - xs[0])

    for percent in range(0, 101, 20):
        y = 520 - 4 * percent
        draw.line((90, y, 1040, y), "#d8e1eb", width=2)
        draw.text((76, y), f"{percent}%", ink, font=font, anchor="rm")
    for x in xs[::max(1, (len(xs) + 10) // 11)]:
        draw.text((x_position(x), 547), str(x), ink, font=font, anchor="mm")
    draw.text((565, 589), xlabel, ink, font=font, anchor="mm")

    legend = 85
    colors = ("#2453ad", "#bd471c", "#028070", "#7953aa", "#6a731c")
    for (name, values), color in zip(series.items(), colors):
        if all(v is None for v in values):
            continue
        draw.line((legend, 82, legend + 26, 82), color, width=5)
        draw.text((legend + 34, 82), name, ink, font=font, anchor="lm")
        legend += 70 + draw.textlength(name, font=font)
        previous = None
        for x, fraction in zip(xs, values, strict=True):
            if fraction is None:
                previous = None
                continue
            point = (x_position(x), 520 - 400 * fraction)
            if previous:
                draw.line([previous, point], color, width=4)
            px, py = point
            draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=color)
            previous = point
    image.save(path)

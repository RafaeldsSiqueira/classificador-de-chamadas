import re

log_path = 'scripts/mass_cleanup.log'

try:
    with open(log_path, 'r') as f:
        content = f.read()

    # Find all folder processing blocks
    folders = re.findall(r"Analisando pasta: (.*?)\n", content)
    
    # Find all stats
    humans = [int(x) for x in re.findall(r"👤 Detectados Humanos \(Movidos\): (\d+)", content)]
    robots = [int(x) for x in re.findall(r"🤖 Confirmados Robôs \(Mantidos\): (\d+)", content)]
    
    # Check consistency
    if len(folders) != len(humans) or len(folders) != len(robots):
        print(f"⚠️ Atenção: Número de pastas ({len(folders)}) difere dos stats encontrados (H:{len(humans)}, R:{len(robots)})")
        # Align by minimum length to avoid crash
        min_len = min(len(folders), len(humans), len(robots))
        folders = folders[:min_len]
        humans = humans[:min_len]
        robots = robots[:min_len]

    print(f"{'PASTA':<40} | {'HUMANOS':<10} | {'ROBÔS':<10}")
    print("-" * 66)
    
    total_h = 0
    total_r = 0
    
    for i in range(len(folders)):
        f = folders[i].strip()
        h = humans[i]
        r = robots[i]
        total_h += h
        total_r += r
        print(f"{f:<40} | {h:<10} | {r:<10}")

    print("-" * 66)
    print(f"{'TOTAL':<40} | {total_h:<10} | {total_r:<10}")
    
except Exception as e:
    print(f"Erro ao ler log: {e}")

"""
Map visualization module for Supply Chain Optimization.
Creates visual maps showing terrain and inventory locations using images.
"""

from PIL import Image, ImageDraw, ImageFont
import os
from typing import List, Tuple, Set, Dict
from supply_chain_optimizer import Terrain


class MapVisualizer:
    """Visualizes the supply chain network with terrain images and inventory markers"""

    def __init__(self, terrain_map: List[List[int]], pictures_dir: str = None):
        """
        Initialize the map visualizer.

        Args:
            terrain_map: 2D grid of terrain type codes
            pictures_dir: Directory containing terrain images
        """
        self.terrain_map = terrain_map
        self.rows = len(terrain_map)
        self.cols = len(terrain_map[0])
        self.pictures_dir = pictures_dir or os.path.join(os.path.dirname(__file__), "pictures")

        self.cell_size = 42
        self.terrain_images = self._load_terrain_images()

    def _load_terrain_images(self) -> Dict[int, Image.Image]:
        """Load terrain images from directory"""
        terrain_images = {}

        terrain_files = {
            1: "1-City.png",
            2: "2-Mountain .png",  # Note the space in filename
            3: "3-Grassland.png",
            4: "4-Forest.png",
            5: "5-Desert.png",
            6: "6-Swamp.png"
        }

        for terrain_code, filename in terrain_files.items():
            filepath = os.path.join(self.pictures_dir, filename)
            if os.path.exists(filepath):
                try:
                    with Image.open(filepath) as img:
                        terrain_images[terrain_code] = img.convert("RGB").resize(
                            (self.cell_size, self.cell_size), Image.Resampling.LANCZOS
                        )
                except Exception as e:
                    print(f"Warning: Could not load {filename}: {e}")
            else:
                print(f"Warning: File not found: {filepath}")

        return terrain_images

    def create_map(self, inventory_locations: Set[Tuple[int, int]] = None,
                   title: str = "", output_file: str = None) -> Image.Image:
        """
        Create a map image with terrain and inventory locations.

        Args:
            inventory_locations: Set of (r, c) inventory coordinates (optional)
            title: Title text to display on map
            output_file: If provided, save image to this file

        Returns:
            PIL Image object
        """
        if not self.terrain_images:
            print("Error: No terrain images loaded!")
            return None

        # Calculate map dimensions
        map_width = self.cols * self.cell_size
        map_height = self.rows * self.cell_size

        # Add space for title, legend, and axis labels
        title_height = 80 if title else 0
        legend_height = 80
        top_margin = 40  # Space for column numbers
        left_margin = 50  # Space for row numbers
        total_width = max(left_margin + map_width + 30, 550)
        total_height = title_height + top_margin + map_height + legend_height

        # Create canvas
        canvas = Image.new('RGB', (total_width, total_height), color='white')
        draw = ImageDraw.Draw(canvas)

        # Draw title
        if title:
            try:
                font = ImageFont.truetype("arial.ttf", 24)
            except:
                font = ImageFont.load_default()

            # Get text bounding box
            bbox = draw.textbbox((0, 0), title, font=font)
            text_width = bbox[2] - bbox[0]
            text_x = (total_width - text_width) // 2
            draw.text((text_x, 20), title, fill='black', font=font)

        # Font for axis labels (larger size)
        try:
            axis_font = ImageFont.truetype("arial.ttf", 16)
        except:
            axis_font = ImageFont.load_default()

        # Draw column numbers (top)
        for c in range(self.cols + 1):  # +1 to show intersection columns
            x = left_margin + c * self.cell_size
            y = title_height + 10
            # Center the text
            text = str(c)
            bbox = draw.textbbox((0, 0), text, font=axis_font)
            text_width = bbox[2] - bbox[0]
            draw.text((x - text_width // 2, y), text, fill='blue', font=axis_font)

        # Draw row numbers (left)
        for r in range(self.rows + 1):  # +1 to show intersection rows
            x = 10
            y = title_height + top_margin + r * self.cell_size
            # Center the text vertically
            text = str(r)
            bbox = draw.textbbox((0, 0), text, font=axis_font)
            text_height = bbox[3] - bbox[1]
            draw.text((x, y - text_height // 2), text, fill='blue', font=axis_font)

        # Draw terrain cells
        for r in range(self.rows):
            for c in range(self.cols):
                terrain_code = self.terrain_map[r][c]
                if terrain_code in self.terrain_images:
                    img = self.terrain_images[terrain_code]
                    x = left_margin + c * self.cell_size
                    y = title_height + top_margin + r * self.cell_size
                    canvas.paste(img, (x, y))

        # Draw inventory locations with red circles
        if inventory_locations:
            for inv_r, inv_c in inventory_locations:
                # Calculate pixel position (center of intersection)
                x = left_margin + inv_c * self.cell_size
                y = title_height + top_margin + inv_r * self.cell_size

                # Draw red circle
                radius = self.cell_size // 4
                draw.ellipse([x - radius, y - radius, x + radius, y + radius],
                           fill='red', outline='darkred', width=3)

                # Draw white center for visibility
                inner_radius = radius // 3
                draw.ellipse([x - inner_radius, y - inner_radius,
                            x + inner_radius, y + inner_radius],
                           fill='white', outline='red', width=2)

        # Draw legend
        legend_y = title_height + top_margin + map_height + 10

        # Legend text
        try:
            legend_font = ImageFont.truetype("arial.ttf", 16)
        except:
            legend_font = ImageFont.load_default()

        legend_text = "Legend: "
        draw.text((10, legend_y), legend_text, fill='black', font=legend_font)

        # Draw legend items
        legend_x = 100
        terrain_names = {
            1: "City", 2: "Mountain", 3: "Grassland",
            4: "Forest", 5: "Desert", 6: "Swamp"
        }

        for i, (code, name) in enumerate(terrain_names.items()):
            if i > 0 and i % 3 == 0:
                legend_x = 100
                legend_y += 20

            # Draw small terrain sample
            if code in self.terrain_images:
                sample = self.terrain_images[code].resize((20, 20), Image.Resampling.LANCZOS)
                canvas.paste(sample, (legend_x, legend_y))

            # Draw terrain name
            draw.text((legend_x + 25, legend_y + 2), name, fill='black', font=legend_font)
            legend_x += 140

        # Add inventory marker to legend
        legend_y += 25
        draw.ellipse((10, legend_y + 3, 21, legend_y + 14), fill="red", outline="darkred")
        draw.text((28, legend_y), "Inventory facility", fill="black", font=legend_font)

        # Save if requested
        if output_file:
            canvas.save(output_file)
            print(f"Map saved to: {output_file}")

        return canvas

    def create_iteration_maps(self, iterations_data: List[Dict], output_dir: str = "iteration_maps"):
        """
        Create a map for each iteration showing the solution evolution.

        Args:
            iterations_data: List of dicts with 'iteration', 'inventories', 'cost', 'description'
            output_dir: Directory to save iteration maps
        """
        # Create output directory if needed
        os.makedirs(output_dir, exist_ok=True)

        print(f"\nGenerating iteration maps in '{output_dir}'...")

        for data in iterations_data:
            iteration = data.get('iteration', 0)
            inventories = data.get('inventories', set())
            cost = data.get('cost', 0)
            description = data.get('description', '')

            # Create title
            title = f"Iteration {iteration}: {description} (Cost: {cost:.0f})"

            # Generate filename
            filename = os.path.join(output_dir, f"iteration_{iteration:03d}.png")

            # Create and save map
            self.create_map(
                inventory_locations=inventories,
                title=title,
                output_file=filename
            )

        print(f"Created {len(iterations_data)} iteration maps")

        # Create a final summary map
        if iterations_data:
            final_data = iterations_data[-1]
            summary_file = os.path.join(output_dir, "final_solution.png")
            self.create_map(
                inventory_locations=final_data.get('inventories', set()),
                title=f"Final Solution (Cost: {final_data.get('cost', 0):.0f})",
                output_file=summary_file
            )


def visualize_solution_progress(optimizer, result, output_dir: str = "iteration_maps"):
    """
    Create visualization maps for solution progress.

    Args:
        optimizer: SupplyChainOptimizer instance
        result: Solution result dictionary
        output_dir: Directory to save maps
    """
    visualizer = MapVisualizer(optimizer.map)

    # Parse log to extract iteration data
    iterations_data = []

    # Initial map (no inventories)
    iterations_data.append({
        'iteration': 0,
        'inventories': set(),
        'cost': float('inf'),
        'description': 'Initial State'
    })

    # Parse log for greedy construction and local search steps
    current_inventories = set()
    iteration = 1

    for log_line in result['log']:
        # Look for facility selections in greedy phase
        if 'Selected inventory at' in log_line:
            # Extract location
            import re
            match = re.search(r'at \((\d+), (\d+)\)', log_line)
            if match:
                r, c = int(match.group(1)), int(match.group(2))
                current_inventories.add((r, c))

        # Look for cost updates
        if 'Current cost with' in log_line and 'facilities:' in log_line:
            match = re.search(r'cost.*?: ([\d.]+)', log_line)
            if match:
                cost = float(match.group(1))
                iterations_data.append({
                    'iteration': iteration,
                    'inventories': current_inventories.copy(),
                    'cost': cost,
                    'description': f'Greedy: {len(current_inventories)} facilities'
                })
                iteration += 1

        # Look for local search operations
        if 'Iteration' in log_line and ('Removed' in log_line or 'Added' in log_line or 'Swapped' in log_line):
            match_removed = re.search(r'Removed \((\d+), (\d+)\)', log_line)
            match_added = re.search(r'Added \((\d+), (\d+)\)', log_line)
            match_swapped = re.search(r'Swapped \((\d+), (\d+)\) -> \((\d+), (\d+)\)', log_line)
            match_cost = re.search(r'cost=([\d.]+)', log_line)

            if match_removed:
                r, c = int(match_removed.group(1)), int(match_removed.group(2))
                current_inventories.discard((r, c))
                desc = f'Removed ({r}, {c})'
            elif match_added:
                r, c = int(match_added.group(1)), int(match_added.group(2))
                current_inventories.add((r, c))
                desc = f'Added ({r}, {c})'
            elif match_swapped:
                r1, c1 = int(match_swapped.group(1)), int(match_swapped.group(2))
                r2, c2 = int(match_swapped.group(3)), int(match_swapped.group(4))
                current_inventories.discard((r1, c1))
                current_inventories.add((r2, c2))
                desc = f'Swapped ({r1},{c1}) -> ({r2},{c2})'
            else:
                desc = 'Local search step'

            if match_cost:
                cost = float(match_cost.group(1))
                iterations_data.append({
                    'iteration': iteration,
                    'inventories': current_inventories.copy(),
                    'cost': cost,
                    'description': desc
                })
                iteration += 1

    # Create the maps
    visualizer.create_iteration_maps(iterations_data, output_dir)

    return output_dir


if __name__ == "__main__":
    # Test the visualizer
    from supply_chain_optimizer import SupplyChainOptimizer, create_example_problem

    print("Testing map visualization...\n")

    # Create example problem
    terrain_map, harbours, stores, terrain_costs, params = create_example_problem()

    # Create visualizer
    visualizer = MapVisualizer(terrain_map)

    # Test 1: Create map with no inventories
    print("Creating map with no inventories...")
    visualizer.create_map(
        inventory_locations=None,
        title="Example Map - No Inventories",
        output_file="test_map_empty.png"
    )

    # Test 2: Create map with some inventories
    print("\nCreating map with sample inventories...")
    sample_inventories = {(1, 3), (1, 5), (4, 4), (7, 2)}
    visualizer.create_map(
        inventory_locations=sample_inventories,
        title="Example Map - Sample Inventories",
        output_file="test_map_with_inventories.png"
    )

    print("\n✓ Test maps created successfully!")
    print("Check test_map_empty.png and test_map_with_inventories.png")

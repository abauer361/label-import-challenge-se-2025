import json
from encord import EncordUserClient
from encord.objects.coordinates import BoundingBoxCoordinates

PROJECT_ID = "80e9e209-962e-4fbb-b3d3-770d50686e52"
SSH_PATH = "/Users/andrewbauer/.ssh/id_ed25519"


def convert_to_encord_format(data):
    # Create a lookup for video dimensions by file_id
    video_dimensions = {}
    for video in data['video_meta']:
        video_dimensions[video['file_id']] = {
            'width': video['width'],
            'height': video['height']
        }
    
    # Group annotations by annotation_id (same object across multiple frames)
    result = {}
    
    for annotation in data['annotations']:
        annotation_id = annotation['annotation_id']
        file_id = annotation['file_id']

        # Get video dimensions for normalization
        video_width = video_dimensions[file_id]['width']
        video_height = video_dimensions[file_id]['height']
        
        # Convert coordinates to bounding box format
        bbox = convert_coordinates_to_bbox(
            annotation['coordinates'], 
            video_width, 
            video_height,
            annotation['frame']
        )
        
        # Add to result, grouped by annotation_id
        if annotation_id not in result:
            result[annotation_id] = []
        
        result[annotation_id].append(bbox)
    
    return result


def convert_coordinates_to_bbox(coordinates, video_width, video_height, frame):
    # Extract x and y values from coordinates
    x_coords = [point['x'] for point in coordinates]
    y_coords = [point['y'] for point in coordinates]
    
    # Find bounding box boundaries
    min_x = min(x_coords)
    max_x = max(x_coords)
    min_y = min(y_coords)
    max_y = max(y_coords)
    
    # Calculate width and height
    width_pixels = max_x - min_x
    height_pixels = max_y - min_y
    
    # Normalized to 0-1 range
    normalized_x = min_x / video_width
    normalized_y = min_y / video_height
    normalized_width = width_pixels / video_width
    normalized_height = height_pixels / video_height
    
    return {
        'frame': frame,
        'x': normalized_x,
        'y': normalized_y,
        'w': normalized_width,
        'h': normalized_height
    }

def upload_labels_to_encord():
    # Create user client w/ auth and get project
    user_client = EncordUserClient.create_with_ssh_private_key(
        ssh_private_key_path=SSH_PATH
    )
    project = user_client.get_project(PROJECT_ID)
    
    # Get the first label row for uploading
    label_rows = project.list_label_rows_v2()
    
    label_row = label_rows[0]
    print(f"Using label row: {label_row.label_hash}")
    print("Test")

    ontology_structure = label_row.ontology_structure
    
    # Load and convert annotation data
    with open('export.json', 'r') as f:
        json_data = json.load(f)
    
    result = convert_to_encord_format(json_data)
    
    # Initialize labels and get ontology as docs told me to
    label_row.initialise_labels()
    ontology_structure = label_row.ontology_structure
    
    ontology_objects = ontology_structure.objects
    
    object_class = ontology_objects[0]
    print(f"Using object class: {object_class.name}")
    
    # Process each annotation_id (each represents one object across frames)
    for annotation_id, frame_annotations in result.items():
        object_instance = object_class.create_instance()
        
        # Set coordinates for each frame where this object appears
        for frame_annotation in frame_annotations:
            object_instance.set_for_frames(
                coordinates=BoundingBoxCoordinates(
                    top_left_x=frame_annotation['x'],
                    top_left_y=frame_annotation['y'],
                    width=frame_annotation['w'],
                    height=frame_annotation['h']
                ),
                frames=int(frame_annotation['frame']),
                overwrite=True
            )
        
        label_row.add_object_instance(object_instance)
    
    print(f"Saving {len(result)} objects to Encord...")
    label_row.save()
    print("Upload completed successfully!")


if __name__ == "__main__":
    upload_labels_to_encord()
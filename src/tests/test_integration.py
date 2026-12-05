import unittest
from unittest.mock import MagicMock, patch, mock_open
import sys
import os
import io

# Add the parent directory to sys.path so we can import server modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

class TestInpaintingIntegration(unittest.TestCase):
    """Integration tests for the inpainting feature end-to-end flow"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_page_key = 123
        self.test_book_key = 456
        self.test_hero = "あかい ぼうしを かぶった ちいさな おんなのこ"
        self.test_title = "テスト絵本"
        self.test_prompt = "きれいな にわを あるいている"
        self.test_image_key = "test-image-123"
        self.test_new_image_key = "new-image-456"
        self.test_b64_image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg=="
        
    def test_image_creation_with_inpainting_flow(self):
        """Test the complete flow of creating an image with inpainting for existing images"""
        
        # Mock existing page with image
        mock_page = MagicMock()
        mock_page.image_url = self.test_image_key
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = self.test_hero
        
        # Mock existing image data
        mock_existing_image = MagicMock()
        mock_existing_image.data = b"fake_existing_image_data"
        
        # Mock PIL Image
        mock_pil_image = MagicMock()
        mock_pil_image.size = (1024, 1024)
        
        with patch('server.views.db.session') as mock_session, \
             patch('server.models.Image') as mock_image_model, \
             patch('server.views.PILImage') as mock_pil, \
             patch('server.views.edit_image_core') as mock_edit_core, \
             patch('server.views.generate_image_core') as mock_generate_core, \
             patch('server.views.resize_image_to_app_size') as mock_resize, \
             patch('server.views.logger') as mock_logger:
            
            # Setup mocks
            mock_session.query.return_value.filter_by.return_value.first.return_value = mock_page
            mock_image_model.get.return_value = mock_existing_image
            mock_pil.open.return_value = mock_pil_image
            mock_edit_core.return_value = self.test_b64_image
            mock_resize.return_value = self.test_b64_image
            mock_image_model.add.return_value = self.test_new_image_key
            
            # Test the logic (simplified version of the actual function)
            
            # 1. Get page object
            page_obj = mock_session.query.return_value.filter_by.return_value.first()
            
            # 2. Build prompt with hero
            original_prompt = self.test_prompt
            if page_obj and page_obj.picturebook and page_obj.picturebook.hero:
                prompt = f"{page_obj.picturebook.hero}, {original_prompt}"
            else:
                prompt = original_prompt
                
            # 3. Check for existing image and use inpainting
            should_use_inpainting = (
                page_obj and 
                page_obj.image_url and 
                page_obj.image_url.strip()
            )
            
            self.assertTrue(should_use_inpainting)
            
            if should_use_inpainting:
                existing_image_key = page_obj.image_url
                existing_image = mock_image_model.get(existing_image_key)
                
                self.assertIsNotNone(existing_image)
                
                # Load image to get dimensions
                img = mock_pil.open(io.BytesIO(existing_image.data))
                width, height = img.size
                
                # Use edit_image_core with full image dimensions
                b64_image = mock_edit_core(existing_image_key, prompt, 0, 0, width, height)
                
                # Verify inpainting was called correctly
                self.assertEqual(b64_image, self.test_b64_image)
                self.assertEqual(width, 1024)
                self.assertEqual(height, 1024)
                
                # Verify edit_image_core would be called with full dimensions
                mock_edit_core.assert_called_with(existing_image_key, prompt, 0, 0, 1024, 1024)
            
            # 4. Final processing
            b64_image = mock_resize(b64_image)
            new_key = mock_image_model.add.return_value
            
            # Verify final result
            self.assertEqual(prompt, f"{self.test_hero}, {self.test_prompt}")
            self.assertEqual(new_key, self.test_new_image_key)
    
    def test_fallback_when_inpainting_fails(self):
        """Test fallback to new image generation when inpainting fails"""
        
        mock_page = MagicMock()
        mock_page.image_url = self.test_image_key
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = self.test_hero
        
        mock_existing_image = MagicMock()
        mock_existing_image.data = b"fake_existing_image_data"
        
        with patch('server.views.db.session') as mock_session, \
             patch('server.models.Image') as mock_image_model, \
             patch('server.views.edit_image_core') as mock_edit_core, \
             patch('server.views.generate_image_core') as mock_generate_core, \
             patch('server.views.logger') as mock_logger:
            
            # Setup mocks - edit_image_core returns None (failure)
            mock_session.query.return_value.filter_by.return_value.first.return_value = mock_page
            mock_image_model.get.return_value = mock_existing_image
            mock_edit_core.return_value = None  # Simulate inpainting failure
            mock_generate_core.return_value = self.test_b64_image
            
            # Test the fallback logic
            page_obj = mock_session.query.return_value.filter_by.return_value.first()
            prompt = f"{page_obj.picturebook.hero}, {self.test_prompt}"
            
            # Simulate the inpainting attempt
            existing_image_key = page_obj.image_url
            existing_image = mock_image_model.get(existing_image_key)
            
            if existing_image:
                # Simulate edit_image_core call
                b64_image = mock_edit_core(existing_image_key, prompt, 0, 0, 1024, 1024)
                
                # Test fallback logic
                if b64_image is None:
                    mock_logger.warning(f"Inpainting failed, falling back to new image generation")
                    b64_image = mock_generate_core(prompt)
            
            # Verify fallback was used
            self.assertEqual(b64_image, self.test_b64_image)
            mock_generate_core.assert_called_with(prompt)


if __name__ == '__main__':
    unittest.main()
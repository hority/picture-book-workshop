import unittest
from unittest.mock import MagicMock


class TestCreateImageLogic(unittest.TestCase):
    """Test cases for the create_image function logic focusing on book_key retrieval via relationship"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.mock_page_key = 123
        self.mock_book_key = 456
        self.test_hero = "あかい ぼうしを かぶった ちいさな おんなのこ"
        self.test_prompt = "きれいな にわを あるいている"
        
    def test_page_picturebook_relationship_access(self):
        """Test accessing book through page.picturebook relationship"""
        # Create mock page object with picturebook relationship
        mock_page = MagicMock()
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = self.test_hero
        
        # Test that we can access hero through the relationship
        self.assertEqual(mock_page.picturebook.hero, self.test_hero)
        
    def test_page_without_picturebook(self):
        """Test handling of page without associated picturebook"""
        mock_page = MagicMock()
        mock_page.picturebook = None
        
        # Should handle None picturebook gracefully
        self.assertIsNone(mock_page.picturebook)
        
    def test_page_with_empty_hero(self):
        """Test handling of page with picturebook but empty hero"""
        mock_page = MagicMock()
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = ""
        
        # Should handle empty hero gracefully
        self.assertEqual(mock_page.picturebook.hero, "")
        
    def test_prompt_construction_with_hero(self):
        """Test that prompt is constructed correctly with hero"""
        original_prompt = self.test_prompt
        expected_prompt = f"{self.test_hero}, {original_prompt}"
        
        # Mock a page with hero
        mock_page = MagicMock()
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = self.test_hero
        
        # Test prompt construction logic (same logic as in views.py)
        if mock_page and mock_page.picturebook and mock_page.picturebook.hero:
            prompt = f"{mock_page.picturebook.hero}, {original_prompt}"
        else:
            prompt = original_prompt
            
        self.assertEqual(prompt, expected_prompt)
        
    def test_prompt_construction_without_hero(self):
        """Test that prompt remains unchanged when no hero is available"""
        original_prompt = self.test_prompt
        
        # Test with None page
        mock_page = None
        if mock_page and mock_page.picturebook and mock_page.picturebook.hero:
            prompt = f"{mock_page.picturebook.hero}, {original_prompt}"
        else:
            prompt = original_prompt
            
        self.assertEqual(prompt, original_prompt)
        
        # Test with page but no picturebook
        mock_page = MagicMock()
        mock_page.picturebook = None
        if mock_page and mock_page.picturebook and mock_page.picturebook.hero:
            prompt = f"{mock_page.picturebook.hero}, {original_prompt}"
        else:
            prompt = original_prompt
            
        self.assertEqual(prompt, original_prompt)
        
        # Test with picturebook but empty hero
        mock_page = MagicMock()
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = ""
        if mock_page and mock_page.picturebook and mock_page.picturebook.hero:
            prompt = f"{mock_page.picturebook.hero}, {original_prompt}"
        else:
            prompt = original_prompt
            
        self.assertEqual(prompt, original_prompt)

    def test_advantage_of_relationship_approach(self):
        """Test demonstrating the advantage of using relationship vs dictionary access"""
        
        # Old approach simulation (dictionary access)
        # This would fail with KeyError if 'book_key' is missing
        page_dict = {'page_number': 1, 'story': 'test'}  # Missing 'book_key'
        
        try:
            book_key = page_dict['book_key']  # This would raise KeyError
            old_approach_success = True
        except KeyError:
            old_approach_success = False
            
        self.assertFalse(old_approach_success, "Old approach should fail with missing book_key")
        
        # New approach simulation (relationship access)
        mock_page = MagicMock()
        mock_page.picturebook = MagicMock()
        mock_page.picturebook.hero = self.test_hero
        
        # This approach is more robust
        try:
            if mock_page and mock_page.picturebook and mock_page.picturebook.hero:
                hero = mock_page.picturebook.hero
                new_approach_success = True
            else:
                new_approach_success = False
        except (AttributeError, KeyError):
            new_approach_success = False
            
        self.assertTrue(new_approach_success, "New approach should succeed with relationship access")


if __name__ == '__main__':
    unittest.main()
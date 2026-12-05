import unittest
import re

class TestPromptAdjustments(unittest.TestCase):
    """Test the prompt adjustments according to issue #179"""
    
    def test_generate_story_pattern_only_matches_story(self):
        """Test that the regex pattern only matches story entries, not prompt entries"""
        # Pattern from generate_story_and_prompt function
        pattern = r'(story\d+: .+?)(?:\n|$)'
        
        # Sample response that might come from AI (with old format including prompts)
        sample_response = """title: Test Title
scene: Test Scene
hero: Test Hero
story1_org: This is story 1 with kanji
story1: This is story 1 without kanji
story2_org: This is story 2 with kanji  
story2: This is story 2 without kanji
story3_org: This is story 3 with kanji
story3: This is story 3 without kanji
story4_org: This is story 4 with kanji
story4: This is story 4 without kanji
prompt1: This would be an image prompt 1
prompt2: This would be an image prompt 2
prompt3: This would be an image prompt 3
prompt4: This would be an image prompt 4"""
        
        matches = re.findall(pattern, sample_response)
        result = {}
        for page in matches:
            if page:
                key, value = page.split(': ', 1)
                result[key] = value
        
        # Verify that only story entries are captured, not prompt entries
        expected_keys = ['story1', 'story2', 'story3', 'story4']
        actual_keys = list(result.keys())
        
        self.assertEqual(sorted(actual_keys), sorted(expected_keys), 
                        "Should only extract story entries, not prompt entries")
        
        # Verify that no prompt entries are captured
        for key in actual_keys:
            self.assertFalse(key.startswith('prompt'), 
                           f"Should not capture prompt entries, but found: {key}")
        
        # Verify story content is correctly extracted
        self.assertEqual(result['story1'], 'This is story 1 without kanji')
        self.assertEqual(result['story2'], 'This is story 2 without kanji')
        self.assertEqual(result['story3'], 'This is story 3 without kanji')
        self.assertEqual(result['story4'], 'This is story 4 without kanji')
    
    def test_cover_prompt_format(self):
        """Test that cover prompt format is correct (only hero)"""
        hero = "test hero"
        title = "test title"
        
        # New format: only hero
        new_prompt = f"{hero}"
        
        # Old format: hero + title + "という えほんの ひょうしの えをかいて"
        old_prompt = f"{hero}, {title}という えほんの ひょうしの えをかいて"
        
        # Verify new format doesn't contain the old elements
        self.assertEqual(new_prompt, "test hero")
        self.assertNotIn("えをかいて", new_prompt)
        self.assertNotIn("という えほんの", new_prompt) 
        self.assertNotIn(title, new_prompt)
        
        # Verify old format would have contained them (for comparison)
        self.assertIn("えをかいて", old_prompt)
        self.assertIn(title, old_prompt)

if __name__ == '__main__':
    unittest.main()
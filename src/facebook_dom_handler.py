"""
Module xử lý DOM Facebook - Tách riêng để dễ bảo trì
"""

import logging
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException


class FacebookDOMHandler:
    """
    Xử lý các thao tác với DOM Facebook
    """
    
    def __init__(self, driver, selectors: dict):
        """
        Khởi tạo FacebookDOMHandler
        
        Tham số:
            driver: Selenium WebDriver instance
            selectors: Dictionary chứa các selector từ config
        """
        self.driver = driver
        self.selectors = selectors
        self.logger = logging.getLogger("FacebookScreenshot.DOMHandler")
    
    def get_post_container(self, include_title: bool = False):
        """
        Lấy container bài viết
        
        Tham số:
            include_title: Có bao gồm tiêu đề "Bài viết của..." không
        
        Trả về:
            WebElement của container bài viết
        """
        xpath = (self.selectors.get('post_container_full') if include_title 
                else self.selectors.get('post_container_content'))
        
        try:
            return self.driver.find_element(By.XPATH, xpath)
        except NoSuchElementException:
            self.logger.warning(f"Không tìm thấy container bài viết")
            return None
    
    def find_element_safe(self, xpath: str, parent=None):
        """
        Tìm element an toàn (không throw exception)
        
        Tham số:
            xpath: XPath selector
            parent: Element cha (None = tìm từ driver)
        
        Trả về:
            WebElement hoặc None
        """
        try:
            if parent:
                return parent.find_element(By.XPATH, xpath)
            else:
                return self.driver.find_element(By.XPATH, xpath)
        except NoSuchElementException:
            return None

    def find_elements_safe(self, xpath: str, parent=None):
        """
        Tìm nhiều elements an toàn

        Tham số:
            xpath: XPath selector
            parent: Element cha (None = tìm từ driver)

        Trả về:
            List các WebElement (rỗng nếu không tìm thấy)
        """
        try:
            if parent:
                return parent.find_elements(By.XPATH, xpath)
            else:
                return self.driver.find_elements(By.XPATH, xpath)
        except Exception:
            return []

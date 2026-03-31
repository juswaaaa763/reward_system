# Add these to the end of accounts/models.py

class Barangay(models.Model):
    """Barangays in Naval, Biliran for easy selection"""
    name = models.CharField(max_length=100, unique=True, help_text='Barangay name')
    code = models.CharField(max_length=10, unique=True, help_text='Barangay code (abbreviation)')
    population = models.IntegerField(default=0, blank=True, help_text='Estimated population')
    is_active = models.BooleanField(default=True, help_text='Enable/disable this barangay')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Barangay'
        verbose_name_plural = 'Barangays'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class Address(models.Model):
    """Predefined addresses/Puroks within barangays for easy selection"""
    barangay = models.ForeignKey(Barangay, on_delete=models.CASCADE, related_name='addresses', help_text='Associated barangay')
    purok = models.CharField(max_length=100, help_text='Purok/Subdivision/Sitio name')
    street = models.CharField(max_length=200, blank=True, null=True, help_text='Street name if applicable')
    description = models.TextField(blank=True, null=True, help_text='Description of location')
    is_active = models.BooleanField(default=True, help_text='Enable/disable this address')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Address'
        verbose_name_plural = 'Addresses'
        ordering = ['barangay', 'purok']
        unique_together = ['barangay', 'purok']
    
    def __str__(self):
        return f"{self.barangay.name} - {self.purok}"

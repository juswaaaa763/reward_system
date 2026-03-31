from django.core.management.base import BaseCommand
from accounts.models import Barangay

class Command(BaseCommand):
    help = 'Load initial barangay data for Naval, Biliran'

    def handle(self, *args, **options):
        barangays = [
            {'name': 'Bairan', 'code': 'BAI', 'population': 0},
            {'name': 'Caibiran', 'code': 'CAI', 'population': 0},
            {'name': 'Cabugao', 'code': 'CAB', 'population': 0},
            {'name': 'Caraycaray', 'code': 'CAR', 'population': 0},
            {'name': 'Catayeran', 'code': 'CAT', 'population': 0},
            {'name': 'Dalahican', 'code': 'DAL', 'population': 0},
            {'name': 'Ginanuran', 'code': 'GIN', 'population': 0},
            {'name': 'Higatangan', 'code': 'HIG', 'population': 0},
            {'name': 'Lambujon', 'code': 'LAM', 'population': 0},
            {'name': 'Lambug', 'code': 'LMB', 'population': 0},
            {'name': 'Lipata', 'code': 'LIP', 'population': 0},
            {'name': 'Mahayag', 'code': 'MAH', 'population': 0},
            {'name': 'Nabuas', 'code': 'NAB', 'population': 0},
            {'name': 'Palangian', 'code': 'PAL', 'population': 0},
            {'name': 'Poblacion', 'code': 'POB', 'population': 0},
            {'name': 'San Fernando', 'code': 'SFE', 'population': 0},
            {'name': 'San Vicente', 'code': 'SVI', 'population': 0},
        ]
        
        created_count = 0
        for barangay_data in barangays:
            barangay, created = Barangay.objects.get_or_create(
                name=barangay_data['name'],
                defaults={
                    'code': barangay_data['code'],
                    'population': barangay_data['population'],
                    'is_active': True
                }
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f'✓ Created barangay: {barangay.name}'))
            else:
                self.stdout.write(self.style.WARNING(f'- Already exists: {barangay.name}'))
        
        self.stdout.write(self.style.SUCCESS(f'\nSuccessfully created {created_count} barangays!'))

"""
Email utilities for user verification notifications
"""
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def get_verification_email_context(user):
    """Generate context for verification email"""
    return {
        'user_name': user.get_full_name(),
        'email': user.email,
        'app_name': 'Community Reward System',
        'support_email': settings.DEFAULT_FROM_EMAIL,
    }


def get_rejection_email_context(user, reason=''):
    """Generate context for rejection email"""
    return {
        'user_name': user.get_full_name(),
        'email': user.email,
        'reason': reason,
        'app_name': 'Community Reward System',
        'support_email': settings.DEFAULT_FROM_EMAIL,
    }


def send_verification_email(user):
    """
    Send email to user notifying them that their account has been verified.
    
    Args:
        user: User instance
    
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    try:
        context = get_verification_email_context(user)
        
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background-color: #4CAF50; color: white; padding: 20px; border-radius: 5px 5px 0 0; text-align: center;">
                        <h2 style="margin: 0;">✓ Account Verified!</h2>
                    </div>
                    
                    <div style="background-color: #f9f9f9; padding: 20px; border: 1px solid #ddd; border-radius: 0 0 5px 5px;">
                        <p>Dear {context['user_name']},</p>
                        
                        <p>Great news! Your account with {context['app_name']} has been <strong>successfully verified</strong>.</p>
                        
                        <p>You can now:</p>
                        <ul>
                            <li>✓ Participate in community events</li>
                            <li>✓ Earn reward points</li>
                            <li>✓ Redeem rewards and vouchers</li>
                            <li>✓ View your achievements and badges</li>
                        </ul>
                        
                        <div style="background-color: #e3f2fd; padding: 15px; border-left: 4px solid #2196F3; margin: 20px 0; border-radius: 4px;">
                            <h3 style="margin-top: 0; color: #1976D2;">Next Steps:</h3>
                            <p style="margin: 10px 0;"><strong>1.</strong> Download the mobile app from your app store</p>
                            <p style="margin: 10px 0;"><strong>2.</strong> Log in with your verified email address</p>
                            <p style="margin: 10px 0;"><strong>3.</strong> Complete your profile to maximize your rewards</p>
                        </div>
                        
                        <p>If you have any questions or need assistance, please don't hesitate to contact us at <strong>{context['support_email']}</strong>.</p>
                        
                        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                        
                        <p style="font-size: 12px; color: #666; margin: 20px 0 0 0;">
                            <strong>Account Email:</strong> {context['email']}<br>
                            <strong>Verification Date:</strong> Today<br>
                            This is an automated message. Please do not reply to this email.
                        </p>
                    </div>
                </div>
            </body>
        </html>
        """
        
        text_content = f"""
        Account Verified!
        
        Dear {context['user_name']},
        
        Great news! Your account with {context['app_name']} has been successfully verified.
        
        You can now:
        • Participate in community events
        • Earn reward points
        • Redeem rewards and vouchers
        • View your achievements and badges
        
        Next Steps:
        1. Download the mobile app from your app store
        2. Log in with your verified email address
        3. Complete your profile to maximize your rewards
        
        If you have any questions or need assistance, please contact us at {context['support_email']}.
        
        Account Email: {context['email']}
        This is an automated message. Please do not reply to this email.
        """
        
        subject = "✓ Your Community Reward Account has been Verified!"
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email]
        )
        email.attach_alternative(html_content, "text/html")
        email.send(fail_silently=False)
        
        logger.info(f"Verification email sent successfully to {user.email}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send verification email to {user.email}: {str(e)}")
        return False


def send_rejection_email(user, reason=''):
    """
    Send email to user notifying them that their account verification was rejected.
    
    Args:
        user: User instance
        reason: Optional reason for rejection
    
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    try:
        context = get_rejection_email_context(user, reason)
        
        reason_html = f"<p><strong>Reason:</strong> {reason}</p>" if reason else ""
        reason_text = f"Reason: {reason}\n" if reason else ""
        
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background-color: #f44336; color: white; padding: 20px; border-radius: 5px 5px 0 0; text-align: center;">
                        <h2 style="margin: 0;">Account Verification Status</h2>
                    </div>
                    
                    <div style="background-color: #f9f9f9; padding: 20px; border: 1px solid #ddd; border-radius: 0 0 5px 5px;">
                        <p>Dear {context['user_name']},</p>
                        
                        <p>Thank you for applying to join {context['app_name']}.</p>
                        
                        <div style="background-color: #ffebee; padding: 15px; border-left: 4px solid #f44336; margin: 20px 0; border-radius: 4px;">
                            <h3 style="margin-top: 0; color: #c62828;">Account Verification Not Approved</h3>
                            <p style="margin: 10px 0;">Unfortunately, your account verification could not be completed at this time.</p>
                            {reason_html}
                        </div>
                        
                        <p><strong>What you can do:</strong></p>
                        <ul>
                            <li>Review the information you provided during registration</li>
                            <li>Ensure all required documents are clear and valid</li>
                            <li>Contact our support team for more information</li>
                            <li>You may reapply after addressing the concerns</li>
                        </ul>
                        
                        <p>If you believe this is an error or need clarification, please reach out to us at <strong>{context['support_email']}</strong>. Our team will be happy to assist you.</p>
                        
                        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                        
                        <p style="font-size: 12px; color: #666; margin: 20px 0 0 0;">
                            <strong>Account Email:</strong> {context['email']}<br>
                            This is an automated message. Please do not reply to this email.
                        </p>
                    </div>
                </div>
            </body>
        </html>
        """
        
        text_content = f"""
        Account Verification Status
        
        Dear {context['user_name']},
        
        Thank you for applying to join {context['app_name']}.
        
        Account Verification Not Approved
        
        Unfortunately, your account verification could not be completed at this time.
        {reason_text}
        
        What you can do:
        • Review the information you provided during registration
        • Ensure all required documents are clear and valid
        • Contact our support team for more information
        • You may reapply after addressing the concerns
        
        If you believe this is an error or need clarification, please contact us at {context['support_email']}. Our team will be happy to assist you.
        
        Account Email: {context['email']}
        This is an automated message. Please do not reply to this email.
        """
        
        subject = "Community Reward System - Verification Status"
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email]
        )
        email.attach_alternative(html_content, "text/html")
        email.send(fail_silently=False)
        
        logger.info(f"Rejection email sent successfully to {user.email}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send rejection email to {user.email}: {str(e)}")
        return False

#!/usr/bin/env python3
"""
Cleanup script: Update existing admin account names to titles only
Admins should only have titles (Chairman, Treasurer, Secretary) as their first_name
and empty string as last_name.
"""

from database import Database

def cleanup_admin_names():
    """Update admin accounts to have only titles"""
    db = Database()
    
    # Map roles to their display titles
    admin_titles = {
        'chairperson': 'Chairman',
        'treasurer': 'Treasurer',
        'secretary': 'Secretary'
    }
    
    print("🔍 Checking existing admin accounts...")
    
    # Get all admin accounts
    admins = db.execute_query('''
        SELECT member_id, role, first_name, last_name 
        FROM Member 
        WHERE role IN ('chairperson', 'treasurer', 'secretary')
        ORDER BY role
    ''')
    
    if not admins:
        print("✅ No admin accounts found. They will be created with correct names on next init.")
        return
    
    updates_needed = 0
    
    for admin in admins:
        title = admin_titles[admin['role']]
        
        # Check if name needs updating
        if admin['first_name'] != title or admin['last_name'] != '':
            updates_needed += 1
            print(f"\n⚠️  Admin account for {admin['role']}:")
            print(f"   Current: {admin['first_name']} {admin['last_name']}")
            print(f"   Will update to: {title} (no last name)")
    
    if updates_needed == 0:
        print("\n✅ All admin accounts already have correct names!")
        return
    
    # Proceed with updates
    print(f"\n📝 Updating {updates_needed} admin account(s)...")
    
    for admin in admins:
        title = admin_titles[admin['role']]
        
        if admin['first_name'] != title or admin['last_name'] != '':
            db.execute_query('''
                UPDATE Member 
                SET first_name = ?, last_name = '' 
                WHERE member_id = ?
            ''', (title, admin['member_id']))
            
            print(f"   ✅ Updated {admin['role']} account: {title}")
    
    print("\n✅ Cleanup complete! All admin accounts now have titles only.")
    print("\n📋 Current admin accounts:")
    
    # Show final result
    admins = db.execute_query('''
        SELECT role, first_name, last_name, email 
        FROM Member 
        WHERE role IN ('chairperson', 'treasurer', 'secretary')
        ORDER BY role
    ''')
    
    for admin in admins:
        name = admin['first_name']
        if admin['last_name']:
            name += f" {admin['last_name']}"
        print(f"   - {admin['role'].upper()}: {name} ({admin['email']})")

if __name__ == '__main__':
    cleanup_admin_names()
